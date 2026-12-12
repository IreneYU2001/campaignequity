import pandas as pd

from core.metrics import (
    compute_channel_scorecard,
    compute_campaign_scorecard,
    compute_weekly_trends,
)


def sample_campaign(**changes):
    row = {
        "date": "2026-01-05",
        "channel": "Google Search",
        "campaign_name": "Test Campaign",
        "spend": 100.0,
        "impressions": 1000,
        "clicks": 50,
        "conversions": 5,
        "revenue": 250.0,
    }
    row.update(changes)
    return pd.DataFrame([row])


def test_zero_conversions():
    df = sample_campaign(conversions=0, revenue=0)
    row = compute_channel_scorecard(df).iloc[0]

    assert pd.isna(row["cpa"])
    assert row["cvr_pct"] == 0
    assert row["roas"] == 0


def test_zero_clicks_and_impressions():
    df = sample_campaign(
        impressions=0, clicks=0,
        conversions=0, revenue=0
    )
    row = compute_channel_scorecard(df).iloc[0]

    assert pd.isna(row["ctr_pct"])
    assert pd.isna(row["cpc"])
    assert pd.isna(row["cvr_pct"])


def test_zero_spend():
    df = sample_campaign(spend=0)

    channel = compute_channel_scorecard(df).iloc[0]
    campaign = compute_campaign_scorecard(df).iloc[0]

    assert pd.isna(channel["roas"])
    assert pd.isna(campaign["roas"])
    assert channel["cpa"] == 0


def test_weekly_trend_cpa():
    df = pd.concat([
        sample_campaign(),
        sample_campaign(
            date="2026-01-12",
            conversions=0,
            revenue=0,
        ),
    ], ignore_index=True)

    trends = compute_weekly_trends(df)

    assert len(trends) == 2
    assert trends.iloc[0]["cpa"] == 20
    assert pd.isna(trends.iloc[1]["cpa"])


def test_mixed_spend_and_conversion_sources():
    campaigns = sample_campaign()

    expenses = pd.DataFrame([{
        "date": "2026-01-05",
        "channel": "Google Search",
        "vendor": "Test Vendor",
        "description": "Offline promotion",
        "amount": 100.0,
    }])

    transactions = pd.DataFrame([{
        "date": "2026-01-05",
        "order_or_signup_id": "ORD-001",
        "value": 150.0,
        "source_reported": "Google Search",
        "new_or_returning": "new",
    }])

    row = compute_channel_scorecard(
        campaigns, expenses, transactions
    ).iloc[0]

    assert row["spend"] == 200
    assert row["cpc"] == 2
    assert row["cvr_pct"] == 10
    assert row["conversions"] == 1
    assert row["cpa"] == 200
    assert row["conversion_basis"] == "Reported transactions"


def test_transaction_outside_reporting_period():
    campaigns = sample_campaign()

    transactions = pd.DataFrame([{
        "date": "2025-01-01",
        "order_or_signup_id": "OLD-001",
        "value": 500.0,
        "source_reported": "Google Search",
        "new_or_returning": "new",
    }])

    row = compute_channel_scorecard(
        campaigns, conversions_df=transactions
    ).iloc[0]

    assert row["conversions"] == 5
    assert row["revenue"] == 250
    assert row["conversion_basis"] == "Platform reported"
