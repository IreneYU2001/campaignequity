"""DuckDB-powered SQL metric layer for Channel Scorecard, Campaign Scorecard, and trends."""

from typing import Optional
import duckdb
import pandas as pd
from core.validation import deduplicate_transactions


def compute_channel_scorecard(
    campaigns_df: pd.DataFrame,
    expenses_df: Optional[pd.DataFrame] = None,
    conversions_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Calculate channel metrics, rankings, and verified new-customer costs via DuckDB SQL."""
    con = duckdb.connect(database=":memory:")
    con.register("campaigns", campaigns_df)

    if expenses_df is not None and not expenses_df.empty:
        con.register("expenses", expenses_df)
    else:
        empty_exp = pd.DataFrame(
            {
                "date": pd.Series(dtype="str"),
                "channel": pd.Series(dtype="str"),
                "vendor": pd.Series(dtype="str"),
                "description": pd.Series(dtype="str"),
                "amount": pd.Series(dtype="float64"),
            }
        )
        con.register("expenses", empty_exp)

    if conversions_df is not None and not conversions_df.empty:
        con.register(
            "conversions_tbl",
            deduplicate_transactions(conversions_df),
        )
    else:
        empty_conv = pd.DataFrame(
            {
                "date": pd.Series(dtype="str"),
                "order_or_signup_id": pd.Series(dtype="str"),
                "value": pd.Series(dtype="float64"),
                "source_reported": pd.Series(dtype="str"),
                "new_or_returning": pd.Series(dtype="str"),
                "zip": pd.Series(dtype="str"),
            }
        )
        con.register("conversions_tbl", empty_conv)

    query = """
    WITH report_window AS (
        SELECT MIN(report_date) AS start_date,
               MAX(report_date) AS end_date
        FROM (
            SELECT CAST(date AS DATE) AS report_date FROM campaigns
            UNION ALL
            SELECT CAST(date AS DATE) AS report_date FROM expenses
        ) AS reporting_dates
    ),
    combined_spend AS (
        SELECT
            channel,
            SUM(CAST(spend AS DOUBLE)) AS total_spend,
            SUM(CAST(spend AS DOUBLE)) AS total_ad_spend,
            COUNT(*) AS campaign_rows,
            SUM(CAST(impressions AS BIGINT)) AS total_impressions,
            SUM(CAST(clicks AS BIGINT)) AS total_clicks,
            SUM(CAST(conversions AS BIGINT)) AS platform_conversions,
            SUM(CAST(COALESCE(revenue, 0.0) AS DOUBLE)) AS platform_revenue
        FROM campaigns
        GROUP BY channel

        UNION ALL

        SELECT
            channel,
            SUM(CAST(amount AS DOUBLE)) AS total_spend,
            0.0 AS total_ad_spend,
            0 AS campaign_rows,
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
            SUM(total_ad_spend) AS ad_spend,
            SUM(campaign_rows) AS campaign_rows,
            SUM(total_impressions) AS impressions,
            SUM(total_clicks) AS clicks,
            SUM(platform_conversions) AS platform_conversions,
            SUM(platform_revenue) AS platform_revenue
        FROM combined_spend
        GROUP BY channel
    ),
    verified_orders AS (
        SELECT
            source_reported AS channel,
            COUNT(*) AS verified_conversions,
            SUM(CASE WHEN LOWER(TRIM(new_or_returning)) = 'new' THEN 1 ELSE 0 END) AS new_customers,
            SUM(CAST(value AS DOUBLE)) AS verified_revenue
        FROM conversions_tbl
        WHERE CAST(date AS DATE) BETWEEN
            (SELECT start_date FROM report_window)
            AND (SELECT end_date FROM report_window)
        GROUP BY source_reported
    ),
    final_metrics AS (
        SELECT
            a.channel,
            ROUND(a.spend, 2) AS spend,
            a.impressions,
            a.clicks,
            COALESCE(v.verified_conversions, a.platform_conversions) AS conversions,
            v.new_customers AS new_customers,
            CASE
                WHEN v.verified_conversions IS NOT NULL
                    THEN 'Reported transactions'
                WHEN a.campaign_rows > 0
                    THEN 'Platform reported'
                ELSE 'No matched conversion data'
            END AS conversion_basis,
            ROUND(COALESCE(v.verified_revenue, a.platform_revenue), 2) AS revenue,
            CASE WHEN a.impressions > 0 THEN ROUND((a.clicks * 100.0) / a.impressions, 2) ELSE NULL END AS ctr_pct,
            CASE WHEN a.clicks > 0 THEN ROUND(a.ad_spend / a.clicks, 2) ELSE NULL END AS cpc,
            CASE
                WHEN a.clicks > 0
                THEN ROUND((a.platform_conversions * 100.0) / a.clicks, 2)
                ELSE NULL
            END AS cvr_pct,
            CASE
                WHEN COALESCE(v.verified_conversions, a.platform_conversions) > 0
                THEN ROUND(a.spend / COALESCE(v.verified_conversions, a.platform_conversions), 2)
                ELSE NULL
            END AS cpa,
            CASE
                WHEN COALESCE(v.new_customers, 0) > 0
                THEN ROUND(a.spend / v.new_customers, 2)
                ELSE NULL
            END AS cost_per_new_customer,
            CASE
                WHEN a.spend > 0
                THEN ROUND(COALESCE(v.verified_revenue, a.platform_revenue) / a.spend, 2)
                ELSE NULL
            END AS roas
        FROM aggregated_channels a
        LEFT JOIN verified_orders v ON a.channel = v.channel
    )
    SELECT
        RANK() OVER (ORDER BY roas DESC, cpa ASC NULLS LAST) AS efficiency_rank,
        *
    FROM final_metrics
    ORDER BY efficiency_rank ASC, spend DESC
    """
    result = con.execute(query).df()
    con.close()
    return result


def compute_campaign_scorecard(campaigns_df: pd.DataFrame) -> pd.DataFrame:
    """Rank individual campaigns by CPA and ROAS using DuckDB SQL."""
    con = duckdb.connect(database=":memory:")
    con.register("campaigns", campaigns_df)

    query = """
    WITH camp AS (
        SELECT
            channel,
            campaign_name,
            ROUND(SUM(CAST(spend AS DOUBLE)), 2) AS spend,
            SUM(CAST(impressions AS BIGINT)) AS impressions,
            SUM(CAST(clicks AS BIGINT)) AS clicks,
            SUM(CAST(conversions AS BIGINT)) AS conversions,
            ROUND(SUM(CAST(COALESCE(revenue, 0.0) AS DOUBLE)), 2) AS revenue
        FROM campaigns
        GROUP BY channel, campaign_name
    )
    SELECT
        RANK() OVER (
            ORDER BY CASE WHEN conversions > 0 THEN spend / conversions ELSE 1e12 END ASC, roas DESC
        ) AS campaign_rank,
        channel,
        campaign_name,
        spend,
        impressions,
        clicks,
        conversions,
        revenue,
        CASE WHEN clicks > 0 THEN ROUND(spend / clicks, 2) ELSE NULL END AS cpc,
        CASE WHEN clicks > 0 THEN ROUND((conversions * 100.0) / clicks, 2) ELSE NULL END AS cvr_pct,
        CASE WHEN conversions > 0 THEN ROUND(spend / conversions, 2) ELSE NULL END AS cpa,
        CASE WHEN spend > 0 THEN ROUND(revenue / spend, 2) ELSE NULL END AS roas
    FROM (
        SELECT
            *,
            CASE WHEN spend > 0 THEN ROUND(revenue / spend, 2) ELSE NULL END AS roas
        FROM camp
    )
    ORDER BY campaign_rank ASC, spend DESC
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
        ROUND(SUM(CAST(spend AS DOUBLE)), 2) AS spend,
        SUM(CAST(conversions AS BIGINT)) AS conversions,
        CASE WHEN SUM(conversions) > 0 THEN ROUND(SUM(spend) / SUM(conversions), 2) ELSE NULL END AS cpa
    FROM campaigns
    GROUP BY 1, 2
    ORDER BY 1 ASC, 2 ASC
    """
    result = con.execute(query).df()
    con.close()
    return result
