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
            excess_per_conv = float(cpa) - break_even_cpa
            est_waste = excess_per_conv * conversions
            findings.append(
                {
                    "severity": "High",
                    "rule": "CPA Above Break-Even",
                    "target": channel,
                    "wasted_spend_est": f"${est_waste:,.2f}",
                    "reason": (
                        f"{channel} costs ${float(cpa):,.2f} per customer, exceeding your "
                        f"${break_even_cpa:,.2f} break-even target. Roughly ${est_waste:,.2f} "
                        "went toward unprofitable acquisition costs."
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

        # Rule 4: Overlapping campaigns inside the same channel
        for channel, grp in df_sorted.groupby("channel"):
            active_campaigns = grp[grp["spend"] > 0]["campaign_name"].unique().tolist()
            if len(active_campaigns) >= 2:
                overlap_spend = grp[grp["campaign_name"].isin(active_campaigns[1:])]["spend"].sum()
                findings.append(
                    {
                        "severity": "Medium",
                        "rule": "Potentially Overlapping Campaigns",
                        "target": f"{channel} ({len(active_campaigns)} concurrent campaigns)",
                        "wasted_spend_est": f"${overlap_spend * 0.20:,.2f}",
                        "reason": (
                            f"{channel} ran {len(active_campaigns)} campaigns concurrently "
                            f"({', '.join(active_campaigns[:3])}), risking audience self-competition and inflated CPCs."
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
