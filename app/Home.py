"""Main Streamlit application for CampaignEquity (Weeks 1-4)."""

from pathlib import Path
import sys
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.budget import render_simulator
from core.audience_gap import compute_attribution_gap, compute_segment_breakdown
from core.demo_data import generate_bakery_demo, generate_nonprofit_demo
from core.metrics import compute_campaign_scorecard, compute_channel_scorecard, compute_weekly_trends
from core.response_curves import fit_channel_response_curves
from core.validation import read_uploaded_file, validate_and_normalize
from core.waste_rules import detect_marketing_waste

st.set_page_config(
    page_title="CampaignEquity | Marketing Waste Analyzer",
    page_icon="📊",
    layout="wide",
)

st.title("CampaignEquity")
st.caption("Small Business Marketing Waste and Customer Acquisition Analyzer | ChiEAC")

st.info(
    "**Privacy Notice:** All uploaded files are processed strictly in memory for your active session "
    "and are never written to disk, a database, or logs. Personal columns (names, emails, phone numbers, "
    "street addresses) are screened and removed where detected. Automated checks cannot identify every form of personal information. Remove personal identifiers before uploading."
)

# Sidebar controls
st.sidebar.header("1. Data Source")
data_mode = st.sidebar.radio(
    "Choose dataset:",
    [
        "Demo 1: Pilsen Bakery (12 Months)",
        "Demo 2: Youth Arts Nonprofit (12 Months)",
        "Upload Your Own Spreadsheets",
    ],
)

break_even_cpa = st.sidebar.number_input(
    "Target Break-Even CPA ($)",
    min_value=1.0,
    max_value=5000.0,
    value=35.0,
    step=5.0,
    help="Maximum amount you can afford to spend to acquire one customer or signup.",
)

campaigns_df = None
expenses_df = None
conversions_df = None
survey_df = None
pii_warnings = []

if data_mode == "Demo 1: Pilsen Bakery (12 Months)":
    demo_dir = ROOT_DIR / "data" / "demo" / "bakery"
    if not (demo_dir / "demo_campaigns.csv").exists():
        generate_bakery_demo(str(demo_dir))
    campaigns_df = pd.read_csv(demo_dir / "demo_campaigns.csv")
    expenses_df = pd.read_csv(demo_dir / "demo_expenses.csv")
    conversions_df = pd.read_csv(demo_dir / "demo_conversions.csv")
    survey_df = pd.read_csv(demo_dir / "demo_survey.csv")
    st.sidebar.success("Loaded Pilsen Bakery demo dataset (5 channels, 4 tables).")

elif data_mode == "Demo 2: Youth Arts Nonprofit (12 Months)":
    demo_dir = ROOT_DIR / "data" / "demo" / "nonprofit"
    if not (demo_dir / "demo_campaigns.csv").exists():
        generate_nonprofit_demo(str(demo_dir))
    campaigns_df = pd.read_csv(demo_dir / "demo_campaigns.csv")
    expenses_df = pd.read_csv(demo_dir / "demo_expenses.csv")
    conversions_df = pd.read_csv(demo_dir / "demo_conversions.csv")
    survey_df = pd.read_csv(demo_dir / "demo_survey.csv")
    st.sidebar.success("Loaded Youth Arts Nonprofit demo dataset (5 channels, 4 tables).")

else:
    st.sidebar.markdown("Upload `.csv` or `.xlsx` files (max 10 MB each):")
    up_campaigns = st.sidebar.file_uploader("1. Campaigns File (Required)", type=["csv", "xlsx"])
    up_expenses = st.sidebar.file_uploader("2. Offline Expenses File (Optional)", type=["csv", "xlsx"])
    up_conversions = st.sidebar.file_uploader("3. Conversions File (Optional)", type=["csv", "xlsx"])
    up_survey = st.sidebar.file_uploader("4. Customer Survey File (Optional)", type=["csv", "xlsx"])

    if up_campaigns is not None:
        try:
            raw_c = read_uploaded_file(up_campaigns)
            campaigns_df, dropped_c = validate_and_normalize(raw_c, "campaigns")
            if dropped_c:
                pii_warnings.append(f"Removed personal or unsupported columns from Campaigns: {len(dropped_c)} column(s)")

            if up_expenses is not None:
                raw_e = read_uploaded_file(up_expenses)
                expenses_df, dropped_e = validate_and_normalize(raw_e, "expenses")
                if dropped_e:
                    pii_warnings.append(f"Removed personal or unsupported columns from Expenses: {len(dropped_e)} column(s)")

            if up_conversions is not None:
                raw_conv = read_uploaded_file(up_conversions)
                conversions_df, dropped_conv = validate_and_normalize(raw_conv, "conversions")
                if dropped_conv:
                    pii_warnings.append(f"Removed personal or unsupported columns from Conversions: {len(dropped_conv)} column(s)")

            if up_survey is not None:
                raw_surv = read_uploaded_file(up_survey)
                survey_df, dropped_surv = validate_and_normalize(raw_surv, "survey")
                if dropped_surv:
                    pii_warnings.append(f"Removed personal or unsupported columns from Survey: {len(dropped_surv)} column(s)")
        except ValueError as err:
            st.error(f"Upload Validation Error: {err}")
            st.stop()

for warn in pii_warnings:
    st.warning(f"Privacy Guardrail Triggered: {warn}")

if campaigns_df is None:
    st.markdown(
        """
        ### Getting Started
        1. Select **Demo 1 (Pilsen Bakery)** or **Demo 2 (Youth Arts Nonprofit)** in the left sidebar, **or**
        2. Upload your **Campaigns** spreadsheet (`.csv` or `.xlsx`) along with optional **Expenses**, **Conversions**, and **Survey** files.
        """
    )
    st.stop()

# Data Check status bar
loaded_tables = ["Campaigns"]
if expenses_df is not None and not expenses_df.empty:
    loaded_tables.append("Expenses")
if conversions_df is not None and not conversions_df.empty:
    loaded_tables.append("Conversions")
if survey_df is not None and not survey_df.empty:
    loaded_tables.append(f"Survey ({len(survey_df)} responses validated)")
st.caption(f"✅ **Data Check Passed:** Active tables in memory — {', '.join(loaded_tables)}.")

# Compute DuckDB Scorecards & Waste Rules
scorecard_df = compute_channel_scorecard(campaigns_df, expenses_df, conversions_df)
campaign_scorecard_df = compute_campaign_scorecard(campaigns_df)
waste_findings = detect_marketing_waste(scorecard_df, campaigns_df, break_even_cpa=break_even_cpa)

# Top KPI summary
total_spend = scorecard_df["spend"].sum()
total_conv = scorecard_df["conversions"].sum()
blended_cpa = (total_spend / total_conv) if total_conv > 0 else None
total_rev = scorecard_df["revenue"].sum()
blended_roas = (total_rev / total_spend) if total_spend > 0 else None

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Marketing Spend", f"${total_spend:,.2f}")
col2.metric("Total Conversions", f"{int(total_conv):,}")
col3.metric("Blended CPA", f"${blended_cpa:,.2f}" if blended_cpa is not None else "N/A")
col4.metric("Blended ROAS", f"{blended_roas:.2f}x" if blended_roas is not None else "N/A")

st.divider()

# Module 2: Channel & Campaign Scorecard
st.header("Channel Scorecard")
st.caption(
    "CPC and CVR use platform-reported campaign data. "
    "Channel CPA and revenue-to-spend ratios include recorded offline expenses. "
    "Matching transactions within the marketing reporting period take priority "
    "over platform-reported conversions. Unmatched channels are excluded. "
    "New-customer costs use transactions marked as new, not unique customer IDs. "
    "Reported attribution does not establish causality."
)
st.markdown("Ranked customer acquisition cost and return across online and offline channels (powered by DuckDB SQL).")

st.dataframe(
    scorecard_df.style.format(
        {
            "spend": "${:,.2f}",
            "revenue": "${:,.2f}",
            "ctr_pct": "{:.2f}%",
            "cpc": "${:,.2f}",
            "cvr_pct": "{:.2f}%",
            "cpa": "${:,.2f}",
            "cost_per_new_customer": "${:,.2f}",
            "roas": "{:.2f}x",
        },
        na_rep="N/A",
    ),
    width="stretch",
    hide_index=True,
)

with st.expander("View Campaign-Level Ranking & Breakdown"):
    st.dataframe(
        campaign_scorecard_df.style.format(
            {
                "spend": "${:,.2f}",
                "revenue": "${:,.2f}",
                "cpc": "${:,.2f}",
                "cvr_pct": "{:.2f}%",
                "cpa": "${:,.2f}",
                "roas": "{:.2f}x",
            },
            na_rep="N/A",
        ),
        width="stretch",
        hide_index=True,
    )

chart_col1, chart_col2 = st.columns(2)
with chart_col1:
    fig_spend = px.bar(
        scorecard_df,
        x="channel",
        y="spend",
        color="channel",
        title="Total Spend by Channel ($)",
        text_auto=".2s",
    )
    fig_spend.update_layout(showlegend=False)
    st.plotly_chart(fig_spend, width="stretch")

with chart_col2:
    valid_cpa = scorecard_df.dropna(subset=["cpa"])
    fig_cpa = px.bar(
        valid_cpa,
        x="channel",
        y="cpa",
        color="channel",
        title="Cost Per Acquisition (CPA) by Channel ($)",
        text_auto=".2f",
    )
    fig_cpa.add_hline(
        y=break_even_cpa,
        line_dash="dash",
        line_color="red",
        annotation_text=f"Break-Even CPA (${break_even_cpa:.0f})",
    )
    fig_cpa.update_layout(showlegend=False)
    st.plotly_chart(fig_cpa, width="stretch")

with st.expander("View Weekly Spend & CPA Trends"):
    trends_df = compute_weekly_trends(campaigns_df)
    fig_trend = px.line(
        trends_df,
        x="week_start",
        y="spend",
        color="channel",
        title="Weekly Spend by Channel ($)",
    )
    st.plotly_chart(fig_trend, width="stretch")

    fig_cpa_trend = px.line(
        trends_df,
        x="week_start",
        y="cpa",
        color="channel",
        markers=True,
        title="Weekly CPA by Channel ($)",
        labels={
            "week_start": "Week",
            "cpa": "CPA ($)",
            "channel": "Channel",
        },
    )
    fig_cpa_trend.add_hline(
        y=break_even_cpa,
        line_dash="dash",
        line_color="red",
        annotation_text="Target Break-Even CPA",
    )
    st.plotly_chart(fig_cpa_trend, width="stretch")

    st.caption(
        "Weekly trends use platform-reported campaign data only. "
        "Offline expenses and separately reported transactions "
        "are excluded. Weeks with zero conversions have no defined CPA."
    )

st.divider()

# Module 3: Waste Finder
st.header("Waste Finder")
st.caption(
    "Flags are diagnostic signals, not confirmed financial losses. "
    "Flagged amounts can overlap and must not be added together."
)
st.markdown("Automated rules-based flags highlighting underperforming spend and campaign inefficiencies.")

if not waste_findings:
    st.success("No major marketing waste flags triggered under your current break-even CPA threshold.")
else:
    for item in waste_findings:
        badge = "🔴" if item["severity"] == "High" else "🟠"
        with st.container(border=True):
            st.markdown(
                f"### {badge} {item['rule']} — **{item['target']}** "
                f"(Estimated Waste / At-Risk Spend: **{item['wasted_spend_est']}**)"
            )
            st.write(item["reason"])

st.divider()

# Module 4 (Week 3): Insights — response curves and Audience Gap Finder
st.header("Insights")
st.warning(
    "**Modeled Scenario:** the curves and ranges below are directional "
    "estimates from past patterns in your own data — not proof of causation "
    "and not a guarantee of future results. Treat them as scenarios to "
    "test, not proven results."
)

st.subheader("Diminishing-Returns Response Curves")
st.markdown(
    "Each curve fits conversions = a × log(1 + spend) to a channel's reporting "
    "periods. A flattening curve means the next dollars buy fewer customers "
    "than the first dollars did."
)

curve_fits = fit_channel_response_curves(campaigns_df)
modeled = [f for f in curve_fits if f["status"] == "ok"]
not_modeled = [f for f in curve_fits if f["status"] != "ok"]

if modeled:
    st.caption(
        "**Modeled Scenario:** marginal conversions and ranges in this table "
        "are modeled estimates from past weekly correlations at each "
        "channel's historical average spend — not guaranteed results or "
        "proof of cause and effect. Test small changes before shifting budget."
    )
    summary_rows = []
    for fit in modeled:
        lo, hi = fit["predicted_range"]
        m_lo, m_hi = fit["marginal_range"]
        summary_rows.append(
            {
                "channel": fit["channel"],
                "periods": fit["n_periods"],
                "avg_period_spend": fit["avg_period_spend"],
                "modeled_conversions_at_avg_spend": fit["predicted_at_avg_spend"],
                "range_low": lo,
                "range_high": hi,
                "extra_conversions_per_next_100": fit["marginal_conversions_per_100"],
                "marginal_range_low": m_lo,
                "marginal_range_high": m_hi,
                "fit_r2": fit["r2"],
                "signal": "low — do not rank" if fit["low_signal"] else "usable",
            }
        )
    st.dataframe(
        pd.DataFrame(summary_rows).style.format(
            {
                "avg_period_spend": "${:,.2f}",
                "modeled_conversions_at_avg_spend": "{:,.1f}",
                "range_low": "{:,.1f}",
                "range_high": "{:,.1f}",
                "extra_conversions_per_next_100": "{:,.2f}",
                "marginal_range_low": "{:,.2f}",
                "marginal_range_high": "{:,.2f}",
                "fit_r2": "{:.2f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.caption(
        "Ranges are the middle 80% of 200 bootstrap refits. Channels marked "
        "'low — do not rank' (R² below 0.10) explain too little of the ups "
        "and downs to compare marginal returns; the simulator will "
        "hold their budget rather than reallocate based on a noisy curve."
    )

    selected_channel = st.selectbox(
        "View a channel's curve:", [f["channel"] for f in modeled]
    )
    selected = next(f for f in modeled if f["channel"] == selected_channel)
    fig_curve = px.scatter(
        selected["observed"],
        x="spend",
        y="conversions",
        title=f"{selected_channel}: observed periods and modeled response curve",
        labels={"spend": "Spend per period ($)", "conversions": "Conversions per period"},
    )
    fig_curve.add_scatter(
        x=selected["curve"]["spend"],
        y=selected["curve"]["predicted_conversions"],
        mode="lines",
        name="Modeled Scenario curve",
    )
    st.plotly_chart(fig_curve, width="stretch")

for fit in not_modeled:
    st.info(f"**{fit['channel']}** is not modeled yet: {fit['reason']}")

st.subheader("Audience Gap Finder")
if survey_df is None or survey_df.empty:
    st.info(
        "Upload a customer survey file (\"How did you hear about us?\") to compare "
        "where customers say they came from against where money is spent."
    )
else:
    gap = compute_attribution_gap(survey_df, campaigns_df, expenses_df)
    st.markdown(
        f"**Attribution gap: {gap['attribution_gap_pct']:.1f}%** of survey "
        f"responses ({gap['unmatched_responses']} of {gap['total_responses']}) name "
        "a source with no matching spend channel — for example word of mouth. "
        "That share is real demand your ad dashboards cannot see."
    )
    st.dataframe(
        gap["table"].style.format(
            {
                "survey_share_pct": "{:.1f}%",
                "spend": "${:,.2f}",
                "spend_share_pct": "{:.1f}%",
                "gap_pp": "{:+.1f} pp",
                "paid_only_survey_share_pct": "{:.1f}%",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.caption(
        "A positive gap means customers mention a source more than its share "
        "of spend; a negative gap means spend share is larger than its share "
        "of mentions. Survey share includes word of mouth; the paid-only "
        "column renormalizes over responses naming a spend channel. Survey "
        "answers are self-reported and can be biased toward memorable channels."
    )

    for segment_col, label in [
        ("language", "Language"),
        ("age_band", "Age band"),
        ("zip", "ZIP code"),
    ]:
        with st.expander(f"Survey segments by {label}"):
            breakdown = compute_segment_breakdown(survey_df, segment_col)
            st.dataframe(breakdown, width="stretch", hide_index=True)
            if breakdown["small_sample"].any():
                st.caption(
                    "Rows marked small_sample have fewer than 10 responses — "
                    "read them as hints, not findings. Metrics for segments "
                    "with fewer than 10 responses are suppressed, and small "
                    "ZIP codes are combined, so no respondent can be singled out."
                )

st.divider()
# Keep widget state separate for each uploaded file or built-in dataset.
source_id = up_campaigns.file_id if data_mode.startswith("Upload") else data_mode
render_simulator(curve_fits, source_id)
