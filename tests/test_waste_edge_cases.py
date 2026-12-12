import pandas as pd

from core.metrics import compute_channel_scorecard
from core.waste_rules import detect_marketing_waste


def make_campaign(date, name, spend):
    return {
        "date": date,
        "channel": "Google Search",
        "campaign_name": name,
        "spend": spend,
        "impressions": 1000,
        "clicks": 50,
        "conversions": 5,
        "revenue": 250.0,
    }


def overlap_findings(campaigns):
    df = pd.DataFrame(campaigns)
    scorecard = compute_channel_scorecard(df)
    findings = detect_marketing_waste(scorecard, df)

    return [
        f for f in findings
        if f["rule"] == "Potentially Overlapping Campaigns"
    ]


def test_sequential_campaigns_do_not_overlap():
    findings = overlap_findings([
        make_campaign("2026-01-01", "Campaign A", 100),
        make_campaign("2026-02-01", "Campaign B", 200),
    ])

    assert findings == []


def test_concurrent_campaigns_trigger_review():
    findings = overlap_findings([
        make_campaign("2026-01-01", "Campaign A", 100),
        make_campaign("2026-01-01", "Campaign B", 200),
    ])

    assert len(findings) == 1
    assert findings[0]["wasted_spend_est"] == "$300.00 under review"


def test_zero_spend_campaign_does_not_overlap():
    findings = overlap_findings([
        make_campaign("2026-01-01", "Campaign A", 100),
        make_campaign("2026-01-01", "Campaign B", 0),
    ])

    assert findings == []


def test_same_campaign_is_not_counted_twice():
    findings = overlap_findings([
        make_campaign("2026-01-01", "Campaign A", 100),
        make_campaign("2026-01-01", "Campaign A", 200),
    ])

    assert findings == []


def get_waste_findings(spend, conversions, target=35):
    row = make_campaign("2026-01-01", "Test Campaign", spend)
    row["conversions"] = conversions
    row["revenue"] = conversions * 50.0

    df = pd.DataFrame([row])
    scorecard = compute_channel_scorecard(df)

    return detect_marketing_waste(
        scorecard, df, break_even_cpa=target
    )


def test_low_conversion_high_spend():
    findings = get_waste_findings(200, 1)
    rules = {f["rule"] for f in findings}

    assert "Low-Conversion Spend" in rules


def test_low_conversion_small_spend():
    findings = get_waste_findings(50, 1)
    rules = {f["rule"] for f in findings}

    assert "Low-Conversion Spend" not in rules


def test_zero_conversion_not_double_flagged():
    findings = get_waste_findings(200, 0)
    rules = {f["rule"] for f in findings}

    assert "Zero-Conversion Spend" in rules
    assert "Low-Conversion Spend" not in rules


def test_cpa_benchmark_gap():
    findings = get_waste_findings(300, 5)

    flag = next(
        f for f in findings
        if f["rule"] == "CPA Above Break-Even"
    )

    assert flag["wasted_spend_est"] == "$125.00"
    assert "not a confirmed financial loss" in flag["reason"]
