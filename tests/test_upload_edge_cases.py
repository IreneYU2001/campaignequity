import pandas as pd
import pytest

from core.validation import validate_and_normalize


def campaign(**changes):
    row = {
        "date": "2026-01-01",
        "channel": "Google Search",
        "campaign_name": "Test Campaign",
        "spend": 100,
        "impressions": 1000,
        "clicks": 50,
        "conversions": 5,
    }
    row.update(changes)
    return pd.DataFrame([row])


def test_unsupported_columns_removed():
    df = campaign(customer_identifier="ABC123")
    cleaned, _ = validate_and_normalize(df, "campaigns")
    assert "customer_identifier" not in cleaned.columns


def test_duplicate_mapped_headers():
    with pytest.raises(ValueError, match="Multiple columns"):
        validate_and_normalize(campaign(cost=100), "campaigns")


def test_personal_identifier_inside_value():
    df = campaign(campaign_name="test@example.com")

    with pytest.raises(ValueError, match="personal identifiers"):
        validate_and_normalize(df, "campaigns")


@pytest.mark.parametrize("value", [None, "", float("inf")])
def test_invalid_spend(value):
    with pytest.raises(ValueError):
        validate_and_normalize(campaign(spend=value), "campaigns")


def test_fractional_impressions():
    with pytest.raises(ValueError, match="Whole numbers"):
        validate_and_normalize(
            campaign(impressions=100.5), "campaigns"
        )


def survey(**changes):
    row = {
        "response_date": "2026-01-01",
        "heard_about_us": "Google Search",
        "language": "English",
        "age_band": "25-34",
        "zip": "02108",
        "would_return": 5,
    }
    row.update(changes)
    return pd.DataFrame([row])


@pytest.mark.parametrize("rating", [0, 6])
def test_survey_rating_out_of_range(rating):
    with pytest.raises(ValueError, match="between 1 and 5"):
        validate_and_normalize(
            survey(would_return=rating), "survey"
        )


def test_zip_leading_zero_preserved():
    cleaned, _ = validate_and_normalize(survey(), "survey")
    assert cleaned.iloc[0]["zip"] == "02108"
