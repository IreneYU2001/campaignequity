# CampaignEquity
**Small Business Marketing Waste and Customer Acquisition Analyzer**

CampaignEquity is a privacy-first marketing intelligence web application built for small businesses and community nonprofits in partnership with the **Chicago Education Advocacy Cooperative (ChiEAC)**.

## Live Application
- **Public App URL:** https://campaignequity-dj98ax7ctnss7jsbwk8e87.streamlit.app/

## Privacy Notice
All uploaded files are processed strictly in memory for the active session and are never written to disk, a database, or logs. Personally identifiable information (names, emails, phone numbers, street addresses) is automatically stripped upon upload.

## Modules
1. **Upload and Data Check** — CSV/XLSX validation, Meta/Google header mapping, personal-data blocking.
2. **Channel Scorecard** — DuckDB SQL spend, CPC, CVR, CPA, cost per new customer, ROAS, weekly trends.
3. **Waste Finder** — plain-English flags for underperforming spend.
4. **Insights** — per-channel diminishing-returns response curves with bootstrap ranges (Modeled Scenario, never proven) and an Audience Gap Finder comparing survey attribution with spend. See [docs/model_notes.md](docs/model_notes.md).
5. **Budget Rescue Simulator** — move campaign spending within each channel's historical limits and compare projected conversions and cost per acquisition (CPA) with 80% ranges. Every estimate is a **Modeled Scenario** based on past patterns. A real experiment is needed to establish cause and effect.

## Try the simulator
Scroll to **Budget Rescue Simulator**. Both original demos have just one channel with a usable curve, so the simulator keeps the current split. Turn on **Use a separate synthetic practice example** to try three channels with a fixed $450 weekly budget. Move a slider, choose **Suggest reallocation**, then use **Reset** to restore the starting split. The practice example changes only the simulator.

![Synthetic practice example with fixed spending, slider edits and the suggested split](docs/budget-rescue.gif)

See [the model notes](docs/model_notes.md#budget-rescue-simulator-week-4) for the limits, uncertainty assumptions and data requirements.

## Core Stack
- **Frontend & Hosting:** Python, Streamlit, Plotly, Streamlit Community Cloud
- **Analytics & Modeling:** DuckDB SQL, pandas, SciPy, statsmodels
- **Reporting & Testing:** fpdf2, openpyxl, Faker, pytest

## How to Run Locally
1. Clone the repository: `git clone https://github.com/IreneYU2001/campaignequity.git`
2. Install dependencies: `pip install -r requirements.txt`
3. Generate demo datasets: `python core/demo_data.py`
4. Start the app: `streamlit run app/Home.py`

## Run Automated Tests
Run `pytest -v` from the repository root.
