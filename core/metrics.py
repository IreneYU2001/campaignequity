"""DuckDB-powered SQL metric layer for Channel Scorecard and trend analysis."""

from typing import Optional
import duckdb
import pandas as pd


def compute_channel_scorecard(
    campaigns_df: pd.DataFrame,
    expenses_df: Optional[pd.DataFrame] = None,
    conversions_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Calculate spend, CPC, CTR, conversion rate, CPA, cost per new customer, and ROAS via DuckDB SQL."""
    con = duckdb.connect(database=":memory:")
    con.register("campaigns", campaigns_df)

    if expenses_df is not None and not expenses_df.empty:
        con.register("expenses", expenses_df)
    else:
        empty_exp = pd.DataFrame(columns=["date", "channel", "vendor", "description", "amount"])
        con.register("expenses", empty_exp)

    if conversions_df is not None and not conversions_df.empty:
        con.register("conversions_tbl", conversions_df)
    else:
        empty_conv = pd.DataFrame(
            columns=["date", "order_or_signup_id", "value", "source_reported", "new_or_returning", "zip"]
        )
        con.register("conversions_tbl", empty_conv)

    query = """
    WITH combined_spend AS (
        SELECT
            channel,
            SUM(spend) AS total_spend,
            SUM(impressions) AS total_impressions,
            SUM(clicks) AS total_clicks,
            SUM(conversions) AS platform_conversions,
            SUM(COALESCE(revenue, 0)) AS platform_revenue
        FROM campaigns
        GROUP BY channel

        UNION ALL

        SELECT
            channel,
            SUM(amount) AS total_spend,
            0 AS total_impressions,
            0 AS total_clicks,
            0 AS platform_conversions,
            0.0 AS platform_revenue
        FROM expenses
        GROUP BY channel
    ),
    aggregated_channels AS (
        SELECT
            channel,
            SUM(total_spend) AS spend,
            SUM(total_impressions) AS impressions,
            SUM(total_clicks) AS clicks,
            SUM(platform_conversions) AS conversions,
            SUM(platform_revenue) AS revenue
        FROM combined_spend
        GROUP BY channel
    ),
    new_customers AS (
        SELECT
            source_reported AS channel,
            COUNT(*) AS verified_orders,
            SUM(CASE WHEN LOWER(TRIM(new_or_returning)) = 'new' THEN 1 ELSE 0 END) AS new_customer_count,
            SUM(value) AS verified_revenue
        FROM conversions_tbl
        GROUP BY source_reported
    )
    SELECT
        a.channel,
        ROUND(a.spend, 2) AS spend,
        CAST(a.impressions AS BIGINT) AS impressions,
        CAST(a.clicks AS BIGINT) AS clicks,
        CAST(GREATEST(a.conversions, COALESCE(n.verified_orders, 0)) AS BIGINT) AS conversions,
        CAST(COALESCE(n.new_customer_count, 0) AS BIGINT) AS new_customers,
        ROUND(GREATEST(a.revenue, COALESCE(n.verified_revenue, 0)), 2) AS revenue,
        CASE WHEN a.impressions > 0 THEN ROUND((a.clicks * 100.0) / a.impressions, 2) ELSE 0.0 END AS ctr_pct,
        CASE WHEN a.clicks > 0 THEN ROUND(a.spend / a.clicks, 2) ELSE NULL END AS cpc,
        CASE WHEN a.clicks > 0 THEN ROUND((GREATEST(a.conversions, COALESCE(n.verified_orders, 0)) * 100.0) / a.clicks, 2) ELSE 0.0 END AS cvr_pct,
        CASE
            WHEN GREATEST(a.conversions, COALESCE(n.verified_orders, 0)) > 0
            THEN ROUND(a.spend / GREATEST(a.conversions, COALESCE(n.verified_orders, 0)), 2)
            ELSE NULL
        END AS cpa,
        CASE
            WHEN COALESCE(n.new_customer_count, 0) > 0
            THEN ROUND(a.spend / n.new_customer_count, 2)
            ELSE NULL
        END AS cost_per_new_customer,
        CASE
            WHEN a.spend > 0
            THEN ROUND(GREATEST(a.revenue, COALESCE(n.verified_revenue, 0)) / a.spend, 2)
            ELSE 0.0
        END AS roas
    FROM aggregated_channels a
    LEFT JOIN new_customers n ON a.channel = n.channel
    ORDER BY a.spend DESC
    """

    result = con.execute(query).df()
    con.close()
    return result


def compute_weekly_trends(campaigns_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate weekly spend, conversions, and CPA trends by channel via DuckDB SQL."""
    con = duckdb.connect(database=":memory:")
    con.register("campaigns", campaigns_df)

    query = """
    SELECT
        DATE_TRUNC('week', CAST(date AS DATE)) AS week_start,
        channel,
        ROUND(SUM(spend), 2) AS spend,
        SUM(conversions) AS conversions,
        CASE WHEN SUM(conversions) > 0 THEN ROUND(SUM(spend) / SUM(conversions), 2) ELSE NULL END AS cpa
    FROM campaigns
    GROUP BY 1, 2
    ORDER BY 1 ASC, 2 ASC
    """
    result = con.execute(query).df()
    con.close()
    return result
