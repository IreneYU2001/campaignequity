"""Unit tests for Week 2 validation, DuckDB scorecard metrics, and waste rules."""

import pandas as pd
import pytest

from core.metrics import compute_channel_scorecard
from core.validation import strip_pii_columns, validate_and_normalize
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
    assert "email" not in cleaned.columns
    assert cleaned.loc[0, "spend"] == 150.0
    assert cleaned.loc[0, "conversions"] == 10


def test_channel_scorecard_calculations():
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
    conversions = pd.DataFrame(
        [
            {
                "date": "2026-01-01",
                "order_or_signup_id": "ORD-1",
                "value": 50.0,
                "source_reported": "Google Search",
                "new_or_returning": "new",
                "zip": "60608",
            }
        ]
        * 5
    )
    scorecard = compute_channel_scorecard(campaigns, conversions_df=conversions)
    row = scorecard.iloc[0]
    assert row["cpa"] == 20.0
    assert row["cpc"] == 2.0
    assert row["roas"] == 2.5
    assert row["cost_per_new_customer"] == 40.0


def test_waste_finder_flags_zero_conversions_and_high_cpa():
    scorecard = pd.DataFrame(
        [
            {"channel": "Facebook Ads", "spend": 400.0, "conversions": 0, "cpa": None, "roas": 0.0},
            {"channel": "Instagram Boost", "spend": 500.0, "conversions": 5, "cpa": 100.0, "roas": 1.1},
        ]
    )
    findings = detect_marketing_waste(scorecard, pd.DataFrame(), break_even_cpa=35.0)
    rules_triggered = [f["rule"] for f in findings]
    assert "Zero-Conversion Spend" in rules_triggered
    assert "CPA Above Break-Even" in rules_triggered
