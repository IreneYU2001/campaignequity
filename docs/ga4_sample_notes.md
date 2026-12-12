# Google Analytics 4 (GA4) Sample Dataset Reference

CampaignEquity uses Google's public GA4 ecommerce sample dataset to explore traffic sources, campaigns, sessions, purchases, and revenue.

## Data Source

- Dataset: bigquery-public-data.ga4_obfuscated_sample_ecommerce
- Available period: November 1, 2020 to January 31, 2021
- Query period: January 1–31, 2021
- Platform: Google BigQuery Sandbox
- Status: Extraction completed and CSV validated on December 11, 2026.

## Reference BigQuery SQL Extraction Query

```sql
SELECT
    PARSE_DATE('%Y%m%d', event_date) AS date,
    COALESCE(traffic_source.source, '(not set)') AS first_user_source,
    COALESCE(traffic_source.medium, '(not set)') AS first_user_medium,
    COALESCE(traffic_source.name, '(not set)') AS first_user_campaign,
    COUNTIF(event_name = 'session_start') AS session_starts,
    COUNTIF(event_name = 'purchase') AS conversions,
    ROUND(SUM(
        CASE WHEN event_name = 'purchase'
        THEN COALESCE(ecommerce.purchase_revenue, 0)
        ELSE 0 END
    ), 2) AS revenue
FROM
    `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE
    _TABLE_SUFFIX BETWEEN '20210101' AND '20210131'
GROUP BY 1, 2, 3, 4
ORDER BY date ASC, conversions DESC;
```

## Limitations

- Session starts are not advertising clicks.
- Traffic source fields describe first-user acquisition.
- Advertising spend and impressions are not provided by this query.
- The dataset is separate from the synthetic business demos.

## Official Reference

https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset


## Extraction Results

- Extraction method: Google BigQuery Sandbox
- Extraction date: December 11, 2026
- CSV file: `data/ga4/ga4_sample.csv`
- Date range: January 1-31, 2021
- Total rows: 304
- Total columns: 7
- Missing values: 0 across all columns
- Total purchase events: 1,204
- Total purchase revenue: 57,350.00 (source currency)

## Data Validation

The exported CSV was loaded and checked using pandas.
Row count, column names, date range, missing values,
purchase event totals, and revenue totals were verified.

The dataset is stored separately from the synthetic
bakery and nonprofit demonstration datasets.

This sample does not contain advertising spend or
impressions and cannot independently support CPA,
CPC, ROAS, or causal attribution calculations.
