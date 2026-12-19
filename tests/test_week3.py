"""Week 3 tests: response curves and Audience Gap Finder."""

import numpy as np
import pandas as pd

from core.audience_gap import compute_attribution_gap, compute_segment_breakdown
from core.response_curves import fit_channel_response_curves


def make_campaigns(channel="Google Search", weeks=20, a=12.0, seed=7):
    rng = np.random.default_rng(seed)
    spend = rng.uniform(50, 600, size=weeks)
    conversions = a * np.log1p(spend) + rng.normal(0, 1.5, size=weeks)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-05", periods=weeks, freq="W").strftime("%Y-%m-%d"),
            "channel": channel,
            "campaign_name": f"{channel} A",
            "spend": spend.round(2),
            "impressions": 1000,
            "clicks": 50,
            "conversions": np.maximum(conversions, 0).round(1),
            "revenue": 0.0,
        }
    )


def test_response_curve_recovers_diminishing_returns():
    results = fit_channel_response_curves(make_campaigns(), bootstrap_samples=50)
    assert len(results) == 1
    fit = results[0]
    assert fit["status"] == "ok"
    assert fit["a"] > 0
    # Fitted curve is concave: marginal return falls as spend rises.
    curve = fit["curve"]
    steps = np.diff(curve["predicted_conversions"].to_numpy())
    assert np.all(np.diff(steps) < 0)
    lo, hi = fit["predicted_range"]
    assert lo <= fit["predicted_at_avg_spend"] <= hi
    assert fit["marginal_conversions_per_100"] > 0


def test_response_curve_reports_insufficient_data():
    results = fit_channel_response_curves(make_campaigns(weeks=4))
    assert results[0]["status"] == "insufficient_data"
    assert "reporting periods" in results[0]["reason"]


def test_response_curve_reports_flat_spend():
    campaigns = make_campaigns()
    campaigns["spend"] = 200.0
    results = fit_channel_response_curves(campaigns)
    assert results[0]["status"] == "insufficient_variation"


def test_response_curve_reports_zero_conversions():
    campaigns = make_campaigns()
    campaigns["conversions"] = 0
    results = fit_channel_response_curves(campaigns)
    assert results[0]["status"] == "no_conversions"


def make_survey():
    rows = []
    for source, n in [("Word of Mouth", 40), ("Google Search", 35), ("Instagram Boost", 25)]:
        for i in range(n):
            rows.append(
                {
                    "response_date": "2026-02-01",
                    "heard_about_us": source,
                    "language": "Spanish" if i % 2 else "English",
                    "age_band": "25-34",
                    "zip": "60608" if i % 3 else "60616",
                    "would_return": 5 if i % 4 else 3,
                }
            )
    return pd.DataFrame(rows)


def test_attribution_gap_counts_unmatched_survey_sources():
    campaigns = pd.DataFrame(
        [
            {"date": "2026-01-05", "channel": "Google Search", "campaign_name": "A",
             "spend": 300.0, "impressions": 1, "clicks": 1, "conversions": 5, "revenue": 0.0},
            {"date": "2026-01-05", "channel": "Instagram Boost", "campaign_name": "B",
             "spend": 700.0, "impressions": 1, "clicks": 1, "conversions": 2, "revenue": 0.0},
        ]
    )
    gap = compute_attribution_gap(make_survey(), campaigns)
    # 40 of 100 responses say word of mouth, which has no spend channel.
    assert gap["attribution_gap_pct"] == 40.0
    table = gap["table"].set_index("source_or_channel")
    assert table.loc["Word of Mouth", "has_spend_channel"] == False  # noqa: E712
    assert table.loc["Instagram Boost", "gap_pp"] < 0  # spend share > survey share


def test_segment_breakdown_flags_small_samples():
    survey = make_survey()
    survey.loc[0, "language"] = "Mandarin"
    breakdown = compute_segment_breakdown(survey, "language").set_index("language")
    assert breakdown.loc["Mandarin", "small_sample"] == True  # noqa: E712
    assert breakdown.loc["English", "small_sample"] == False  # noqa: E712
    assert breakdown["responses"].sum() == len(survey)


def test_low_signal_flag_and_marginal_range():
    # Conversions unrelated to spend: curve must be flagged low-signal.
    campaigns = make_campaigns()
    rng = np.random.default_rng(3)
    campaigns["conversions"] = rng.uniform(0, 20, size=len(campaigns)).round(1)
    fit = fit_channel_response_curves(campaigns, bootstrap_samples=30)[0]
    assert fit["status"] == "ok"
    assert fit["low_signal"] is True
    m_lo, m_hi = fit["marginal_range"]
    assert m_lo <= fit["marginal_conversions_per_100"] <= m_hi
    assert fit["bootstrap_fits"] > 0


def test_segment_suppression_and_zip_combining():
    survey = make_survey()
    survey.loc[0, "language"] = "Mandarin"  # single response
    breakdown = compute_segment_breakdown(survey, "language").set_index("language")
    assert breakdown.loc["Mandarin", "suppressed"] == True  # noqa: E712
    assert pd.isna(breakdown.loc["Mandarin", "avg_would_return"])

    survey.loc[1, "zip"] = "99999"  # single-response ZIP gets combined
    zip_breakdown = compute_segment_breakdown(survey, "zip")
    assert "99999" not in set(zip_breakdown["zip"])
    assert zip_breakdown["responses"].sum() == len(survey)
