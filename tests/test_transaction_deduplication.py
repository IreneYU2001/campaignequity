import pandas as pd
import pytest

from core.validation import validate_and_normalize
from core.metrics import compute_channel_scorecard


def make_transaction(order_id="ORD-001", value=100.0):
    return {
        "date": "2026-01-05",
        "order_or_signup_id": order_id,
        "value": value,
        "source_reported": "Google Search",
        "new_or_returning": "new",
        "zip": "60608",
    }


def test_identical_transactions_are_deduplicated():
    df = pd.DataFrame([
        make_transaction(),
        make_transaction(),
    ])

    cleaned, _ = validate_and_normalize(df, "conversions")

    assert len(cleaned) == 1
    assert cleaned["value"].sum() == 100


def test_conflicting_transaction_ids_raise_error():
    df = pd.DataFrame([
        make_transaction(value=100),
        make_transaction(value=200),
    ])

    with pytest.raises(ValueError, match="Conflicting records"):
        validate_and_normalize(df, "conversions")


@pytest.mark.parametrize("order_id", ["", "   ", None])
def test_missing_transaction_id_raises_error(order_id):
    df = pd.DataFrame([
        make_transaction(order_id=order_id)
    ])

    with pytest.raises(ValueError, match="Transaction IDs"):
        validate_and_normalize(df, "conversions")


def test_scorecard_does_not_double_count_transactions():
    campaigns = pd.DataFrame([{
        "date": "2026-01-05",
        "channel": "Google Search",
        "campaign_name": "Search Campaign",
        "spend": 100.0,
        "impressions": 1000,
        "clicks": 50,
        "conversions": 2,
        "revenue": 250.0,
    }])

    conversions = pd.DataFrame([
        make_transaction("ORD-001", 100),
        make_transaction("ORD-001", 100),
        make_transaction("ORD-002", 150),
    ])

    row = compute_channel_scorecard(
        campaigns,
        conversions_df=conversions
    ).iloc[0]

    assert row["conversions"] == 2
    assert row["revenue"] == 250
    assert row["cpa"] == 50
    assert row["roas"] == 2.5
    assert row["new_customers"] == 2
    assert row["cost_per_new_customer"] == 50
