"""Audience Gap Finder (Week 3).

Compares where customers say they came from (survey "How did you hear
about us?") against where money is actually spent (campaigns + offline
expenses), and breaks survey responses down by language, age band, and
ZIP code. Segments with few responses are flagged, not hidden, so a
handful of answers never looks like a finding.
"""

from typing import Dict, Optional

import pandas as pd

SMALL_SAMPLE_N = 10
# Disclosure floor: below this many responses, segment metrics are
# suppressed (not just flagged) and small ZIP codes are combined, so a
# handful of respondents in a neighborhood cannot be singled out.
SUPPRESS_N = 10


def _normalize(name: object) -> str:
    return " ".join(str(name).strip().lower().split())


def compute_attribution_gap(
    survey_df: pd.DataFrame,
    campaigns_df: pd.DataFrame,
    expenses_df: Optional[pd.DataFrame] = None,
) -> Dict:
    """Survey source share vs. spend share, channel by channel.

    Returns a table covering every survey source and every spend
    channel (matched case-insensitively), plus the attribution gap:
    the share of survey responses naming a source with no matching
    spend channel (for example word of mouth).
    """
    spend_by_channel: Dict[str, float] = {}
    display_name: Dict[str, str] = {}

    def add_spend(frame: Optional[pd.DataFrame], amount_col: str) -> None:
        if frame is None or frame.empty:
            return
        amounts = pd.to_numeric(frame[amount_col], errors="coerce").fillna(0.0)
        for channel, amount in zip(frame["channel"], amounts):
            key = _normalize(channel)
            spend_by_channel[key] = spend_by_channel.get(key, 0.0) + float(amount)
            display_name.setdefault(key, str(channel))

    add_spend(campaigns_df, "spend")
    add_spend(expenses_df, "amount")
    total_spend = sum(spend_by_channel.values())

    survey_counts = survey_df["heard_about_us"].astype(str).value_counts()
    total_responses = int(survey_counts.sum())
    survey_by_key: Dict[str, int] = {}
    for source, count in survey_counts.items():
        key = _normalize(source)
        survey_by_key[key] = survey_by_key.get(key, 0) + int(count)
        display_name.setdefault(key, str(source))

    rows = []
    unmatched_responses = 0
    matched_responses = sum(
        count for key, count in survey_by_key.items() if key in spend_by_channel
    )
    for key in sorted(set(survey_by_key) | set(spend_by_channel)):
        responses = survey_by_key.get(key, 0)
        spend = spend_by_channel.get(key, 0.0)
        survey_share = responses / total_responses if total_responses else 0.0
        spend_share = spend / total_spend if total_spend else 0.0
        if key not in spend_by_channel:
            unmatched_responses += responses
        rows.append(
            {
                "source_or_channel": display_name[key],
                "survey_responses": responses,
                "survey_share_pct": round(survey_share * 100, 1),
                "spend": round(spend, 2),
                "spend_share_pct": round(spend_share * 100, 1),
                "gap_pp": round((survey_share - spend_share) * 100, 1),
                # Share among survey responses naming a paid/spend channel
                # only, so word of mouth in the all-source denominator does
                # not make every paid channel look under-attributed.
                "paid_only_survey_share_pct": round(responses / matched_responses * 100, 1)
                if key in spend_by_channel and matched_responses
                else None,
                "has_spend_channel": key in spend_by_channel,
            }
        )

    table = pd.DataFrame(rows).sort_values("survey_share_pct", ascending=False).reset_index(drop=True)
    return {
        "table": table,
        "total_responses": total_responses,
        "attribution_gap_pct": round(unmatched_responses / total_responses * 100, 1)
        if total_responses
        else 0.0,
        "unmatched_responses": unmatched_responses,
    }


def compute_segment_breakdown(survey_df: pd.DataFrame, segment_col: str) -> pd.DataFrame:
    """Response count, share, and would-return summary per segment value."""
    df = survey_df.copy()
    df["would_return"] = pd.to_numeric(df["would_return"], errors="coerce")
    if segment_col == "zip":
        df[segment_col] = df[segment_col].astype(str)
        counts = df[segment_col].value_counts()
        small_zips = counts[counts < SUPPRESS_N].index
        df.loc[df[segment_col].astype(str).isin(small_zips), segment_col] = (
            "Other ZIPs (combined, small counts)"
        )
    total = len(df)
    grouped = df.groupby(df[segment_col].astype(str))
    rows = []
    for value, group in grouped:
        n = len(group)
        rows.append(
            {
                segment_col: value,
                "responses": n,
                "share_pct": round(n / total * 100, 1) if total else 0.0,
                "avg_would_return": round(float(group["would_return"].mean()), 2)
                if n >= SUPPRESS_N and group["would_return"].notna().any()
                else None,
                "pct_would_return_4plus": round(float((group["would_return"] >= 4).mean() * 100), 1)
                if n >= SUPPRESS_N
                else None,
                "small_sample": n < SMALL_SAMPLE_N,
                "suppressed": n < SUPPRESS_N,
            }
        )
    return (
        pd.DataFrame(rows)
        .sort_values("responses", ascending=False)
        .reset_index(drop=True)
    )
