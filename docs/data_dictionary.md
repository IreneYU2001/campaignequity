# CampaignEquity Data Dictionary

All uploaded spreadsheets are processed strictly in memory for the active session and are never stored on disk. Personally identifiable information (names, emails, phone numbers, street addresses) is blocked or stripped upon upload.

## 1. `campaigns.csv` / `campaigns.xlsx`
| Column | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `date` | Date (`YYYY-MM-DD`) | Yes | Reporting date or week start date |
| `channel` | String | Yes | Marketing channel (e.g., `Google Search`, `Instagram Boost`) |
| `campaign_name` | String | Yes | Campaign identifier or title |
| `spend` | Float | Yes | Total ad spend in USD |
| `impressions` | Integer | Yes | Ad impressions count |
| `clicks` | Integer | Yes | Link or ad clicks count |
| `conversions` | Integer | Yes | Tracked conversions or purchases |
| `revenue` | Float | No | Attributed conversion revenue in USD |

## 2. `expenses.csv` / `expenses.xlsx`
| Column | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `date` | Date (`YYYY-MM-DD`) | Yes | Expense date |
| `channel` | String | Yes | Offline or non-ad-platform channel (e.g., `Local Print & Flyers`) |
| `vendor` | String | Yes | Vendor or print shop name |
| `description` | String | Yes | Brief description of the expense |
| `amount` | Float | Yes | Total expense amount in USD |

## 3. `conversions.csv` / `conversions.xlsx`
| Column | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `date` | Date (`YYYY-MM-DD`) | Yes | Order or signup date |
| `order_or_signup_id` | String | Yes | Anonymized random ID (no names or emails) |
| `value` | Float | Yes | Transaction or signup value in USD |
| `source_reported` | String | Yes | Platform or UTM source |
| `new_or_returning` | String | Yes | Customer status (`new` or `returning`) |
| `zip` | String | No | 5-digit postal ZIP code |

## 4. `survey.csv` / `survey.xlsx`
| Column | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `response_date` | Date (`YYYY-MM-DD`) | Yes | Survey submission date |
| `heard_about_us` | String | Yes | Self-reported discovery source |
| `language` | String | Yes | Preferred customer language |
| `age_band` | String | Yes | Age bracket (e.g., `25-34`) |
| `zip` | String | Yes | 5-digit postal ZIP code |
| `would_return` | Integer | Yes | Satisfaction/retention score from `1` to `5` |
