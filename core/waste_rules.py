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

    # Rule 1 & 2: Channel-level zero conversions & CPA above break-even
    for _, row in scorecard_df.iterrows():
        channel = row["channel"]
        spend = float(row["spend"])
        conversions = int(row["conversions"])
        cpa = row["cpa"]

        if spend > 0 and conversions == 0:
            findings.append(
                {
                    "severity": "High",
                    "rule": "Zero-Conversion Spend",
                    "target": channel,
                    "wasted_spend_est": f"${spend:,.2f}",
                    "reason": (
                        f"You spent ${spend:,.2f} on {channel} with 0 tracked conversions. "
                        "Pause spending or check that conversion tracking is connected."
                    ),
                }
            )
            continue

        if pd.notna(cpa) and float(cpa) > break_even_cpa:
            est_waste = max(
                0.0, spend - break_even_cpa * conversions
            )
            findings.append(
                {
                    "severity": "High",
                    "rule": "CPA Above Break-Even",
                    "target": channel,
                    "wasted_spend_est": f"${est_waste:,.2f}",
                    "reason": (
                        f"{channel} costs ${float(cpa):,.2f} per customer, exceeding your "
                        f"${break_even_cpa:,.2f} break-even target. Roughly ${est_waste:,.2f} "
                        "exceeds the target acquisition budget. This is a benchmark gap, not a confirmed financial loss."
                    ),
                }
            )

        # Near-zero conversion rule
        if spend >= max(100.0, 3 * break_even_cpa) and 0 < conversions <= 2:
            findings.append(
                {
                    "severity": "Medium",
                    "rule": "Low-Conversion Spend",
                    "target": channel,
                    "wasted_spend_est": f"${spend:,.2f} under review",
                    "reason": (
                        f"{channel} recorded only {conversions} conversions "
                        f"despite spending ${spend:,.2f}. "
                        "Review tracking, audience targeting, and landing "
                        "page performance before changing the budget."
                    ),
                }
            )

    if campaigns_df is not None and not campaigns_df.empty:
        df_sorted = campaigns_df.sort_values("date")

        # Rule 3: Rising cost with flat conversions (compare first half vs second half of timeline)
        for channel, grp in df_sorted.groupby("channel"):
            weekly = grp.groupby("date", as_index=False).agg(spend=("spend", "sum"), conversions=("conversions", "sum"))
            if len(weekly) >= 6:
                mid = len(weekly) // 2
                early_spend = weekly.iloc[:mid]["spend"].mean()
                late_spend = weekly.iloc[mid:]["spend"].mean()
                early_conv = weekly.iloc[:mid]["conversions"].mean()
                late_conv = weekly.iloc[mid:]["conversions"].mean()

                if early_spend > 0 and late_spend >= early_spend * 1.25 and late_conv <= early_conv * 1.05:
                    extra_spend = (late_spend - early_spend) * len(weekly.iloc[mid:])
                    findings.append(
                        {
                            "severity": "Medium",
                            "rule": "Rising Cost with Flat Results",
                            "target": channel,
                            "wasted_spend_est": f"${max(0.0, extra_spend):,.2f}",
                            "reason": (
                                f"Average period spend on {channel} rose by "
                                f"{((late_spend / early_spend) - 1) * 100:.0f}% (from ${early_spend:,.2f} to "
                                f"${late_spend:,.2f}), while conversions stayed flat ({early_conv:.1f} vs. {late_conv:.1f})."
                            ),
                        }
                    )

        # Rule 4: Campaigns active during the same reporting period
        for channel, grp in df_sorted.groupby("channel"):
            active = grp[grp["spend"] > 0].copy()

            daily_counts = active.groupby("date")["campaign_name"].nunique()
            overlap_dates = daily_counts[daily_counts >= 2].index

            if len(overlap_dates) == 0:
                continue

            overlapping = active[active["date"].isin(overlap_dates)]
            overlap_spend = overlapping["spend"].sum()
            campaign_count = overlapping["campaign_name"].nunique()

            findings.append(
                {
                    "severity": "Medium",
                    "rule": "Potentially Overlapping Campaigns",
                    "target": channel,
                    "wasted_spend_est": f"${overlap_spend:,.2f} under review",
                    "reason": (
                        f"{campaign_count} campaigns had concurrent spend "
                        f"across {len(overlap_dates)} reporting dates. "
                        "Review audience targeting and campaign objectives "
                        "for possible duplication. Concurrent spend alone "
                        "does not prove audience overlap or wasted budget."
                    ),
                }
            )

        # Rule 5: Recent 4-period campaign slump
        recent_dates = sorted(df_sorted["date"].unique())[-4:]
        recent_df = df_sorted[df_sorted["date"].isin(recent_dates)]
        camp_summary = recent_df.groupby(["channel", "campaign_name"], as_index=False).agg(
            recent_spend=("spend", "sum"), recent_conv=("conversions", "sum")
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
                            f"Over the last 4 reporting periods, '{crow['campaign_name']}' "
                            f"spent ${crow['recent_spend']:,.2f} with 0 conversions."
                        ),
                    }
                )

    return findings
