"""Rules-based marketing waste detection with plain-English explanations."""

from typing import Dict, List
import pandas as pd


def detect_marketing_waste(
    scorecard_df: pd.DataFrame,
    campaigns_df: pd.DataFrame,
    break_even_cpa: float = 35.0,
) -> List[Dict[str, str]]:
    """Evaluate channels and campaigns for wasted spend and return plain-English findings."""
    findings: List[Dict[str, str]] = []

    # 1. Channel-level checks
    for _, row in scorecard_df.iterrows():
        channel = row["channel"]
        spend = float(row["spend"])
        conversions = int(row["conversions"])
        cpa = row["cpa"]
        roas = float(row["roas"])

        # Rule A: Spend with zero conversions
        if spend > 0 and conversions == 0:
            findings.append(
                {
                    "severity": "High",
                    "rule": "Zero-Conversion Spend",
                    "target": channel,
                    "wasted_spend_est": f"${spend:,.2f}",
                    "reason": (
                        f"You spent ${spend:,.2f} on {channel} with 0 tracked conversions. "
                        "Pause spending or verify that tracking links are properly connected."
                    ),
                }
            )
            continue

        # Rule B: CPA above break-even threshold
        if pd.notna(cpa) and float(cpa) > break_even_cpa:
            excess_per_conv = float(cpa) - break_even_cpa
            est_waste = excess_per_conv * conversions
            findings.append(
                {
                    "severity": "High",
                    "rule": "CPA Above Break-Even",
                    "target": channel,
                    "wasted_spend_est": f"${est_waste:,.2f}",
                    "reason": (
                        f"{channel} costs ${float(cpa):,.2f} per customer, which is above your "
                        f"${break_even_cpa:,.2f} break-even target. Roughly ${est_waste:,.2f} "
                        "went toward unprofitable acquisition costs."
                    ),
                }
            )

        # Rule C: Low ROAS despite high share of spend
        total_budget = scorecard_df["spend"].sum()
        spend_share = (spend / total_budget) if total_budget > 0 else 0
        if spend_share >= 0.30 and roas < 1.2:
            findings.append(
                {
                    "severity": "Medium",
                    "rule": "Oversaturated High-Spend Channel",
                    "target": channel,
                    "wasted_spend_est": f"${spend * 0.25:,.2f}",
                    "reason": (
                        f"{channel} consumes {spend_share * 100:.0f}% of your budget (${spend:,.2f}) "
                        f"but returns only {roas:.2f}x revenue per dollar spent, signaling diminishing returns."
                    ),
                }
            )

    # 2. Recent campaign-level slump (last 4 weeks zero-conversion drain)
    if not campaigns_df.empty:
        df_sorted = campaigns_df.sort_values("date")
        recent_dates = sorted(df_sorted["date"].unique())[-4:]
        recent_df = df_sorted[df_sorted["date"].isin(recent_dates)]

        camp_summary = (
            recent_df.groupby(["channel", "campaign_name"], as_index=False)
            .agg(recent_spend=("spend", "sum"), recent_conv=("conversions", "sum"))
        )
        for _, crow in camp_summary.iterrows():
            if crow["recent_spend"] >= 100 and crow["recent_conv"] == 0:
                findings.append(
                    {
                        "severity": "High",
                        "rule": "Recent Zero-Conversion Campaign",
                        "target": f"{crow['channel']} — {crow['campaign_name']}",
                        "wasted_spend_est": f"${crow['recent_spend']:,.2f}",
                        "reason": (
                            f"In the most recent 4 reporting periods, '{crow['campaign_name']}' "
                            f"spent ${crow['recent_spend']:,.2f} with 0 conversions."
                        ),
                    }
                )

    return findings
