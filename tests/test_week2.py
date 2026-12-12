"""Comprehensive unit tests for Week 1 & Week 2 validation, metrics, and waste rules."""

import pandas as pd
import pytest

from core.metrics import compute_campaign_scorecard, compute_channel_scorecard
from core.validation import validate_and_normalize
from core.waste_rules import detect_marketing_waste


def test_pii_stripping_and_header_mapping():
    raw_df = pd.DataFrame(
        [
            {
                "Reporting Starts": "2026-01-01",
                "Platform": "Meta Ads",
                "Campaign": "Holiday Promo",
                "Amount Spent (USD)": "$150.00",
                "Impressions": 3000,
                "Link Clicks": 120,
                "Results": 10,
                "Customer Email": "test@example.com",
                "Phone Number": "312-555-0199",
            }
        ]
    )
    cleaned, dropped = validate_and_normalize(raw_df, "campaigns")
    assert "Customer Email" in dropped
    assert "Phone Number" in dropped
    assert cleaned.loc[0, "spend"] == 150.0
    assert cleaned.loc[0, "conversions"] == 10


def test_survey_validation_and_pii_blocking():
    raw_survey = pd.DataFrame(
        [
            {
                "Timestamp": "2026-02-01",
                "Source": "Word of Mouth",
                "Language": "Spanish",
                "Age": "25-34",
                "Zip Code": "60608",
                "Would Return": 5,
                "Full Name": "Maria Lopez",
            }
        ]
    )
    cleaned, dropped = validate_and_normalize(raw_survey, "survey")
    assert "Full Name" in dropped
    assert cleaned.loc[0, "heard_about_us"] == "Word of Mouth"
    assert cleaned.loc[0, "would_return"] == 5


def test_invalid_numeric_values_raise_error():
    bad_df = pd.DataFrame(
        [
            {
                "date": "2026-01-01",
                "channel": "Google Search",
                "campaign_name": "Bad Row",
                "spend": "not_a_number",
                "impressions": 100,
                "clicks": 10,
                "conversions": 1,
            }
        ]
    )
    with pytest.raises(ValueError, match="Invalid non-numeric"):
        validate_and_normalize(bad_df, "campaigns")


def test_all_scorecard_metrics_and_optional_empty_tables():
    campaigns = pd.DataFrame(
        [
            {
                "date": "2026-01-01",
                "channel": "Google Search",
                "campaign_name": "Search A",
                "spend": 200.0,
                "impressions": 2000,
                "clicks": 100,
                "conversions": 10,
                "revenue": 500.0,
            }
        ]
    )
    # Test with no optional tables (only campaigns)
    solo_scorecard = compute_channel_scorecard(campaigns)
    row = solo_scorecard.iloc[0]
    assert row["ctr_pct"] == 5.0
    assert row["cpc"] == 2.0
    assert row["cvr_pct"] == 10.0
    assert row["cpa"] == 20.0
    assert row["roas"] == 2.5
    assert pd.isna(row["cost_per_new_customer"])

    # Test with conversions table providing new customers
    conversions = pd.DataFrame(
        [
            {
                "date": "2026-01-01",
                "order_or_signup_id": f"ORD-{i}",
                "value": 50.0,
                "source_reported": "Google Search",
                "new_or_returning": "new" if i < 5 else "returning",
                "zip": "60608",
            }
            for i in range(10)
        ]
    )
    full_scorecard = compute_channel_scorecard(campaigns, conversions_df=conversions)
    assert full_scorecard.iloc[0]["cost_per_new_customer"] == 40.0

    camp_rank = compute_campaign_scorecard(campaigns)
    assert camp_rank.iloc[0]["campaign_rank"] == 1


def test_waste_finder_all_rules():
    scorecard = pd.DataFrame(
        [
            {"channel": "Facebook Ads", "spend": 400.0, "conversions": 0, "cpa": None, "roas": 0.0},
            {"channel": "Instagram Boost", "spend": 600.0, "conversions": 6, "cpa": 100.0, "roas": 0.8},
        ]
    )
    campaigns = pd.DataFrame(
        [
            {"date": f"2026-01-0{i}", "channel": "Instagram Boost", "campaign_name": "Boost 1", "spend": 100.0 if i <= 3 else 200.0, "impressions": 1000, "clicks": 50, "conversions": 2, "revenue": 60.0}
            for i in range(1, 7)
        ]
        + [
            {"date": "2026-01-01", "channel": "Instagram Boost", "campaign_name": "Boost 2", "spend": 80.0, "impressions": 800, "clicks": 30, "conversions": 1, "revenue": 30.0}
        ]
    )
    findings = detect_marketing_waste(scorecard, campaigns, break_even_cpa=35.0)
    rules = {f["rule"] for f in findings}
    assert "Zero-Conversion Spend" in rules
    assert "CPA Above Break-Even" in rules
    assert "Rising Cost with Flat Results" in rules
    assert "Potentially Overlapping Campaigns" in rules
