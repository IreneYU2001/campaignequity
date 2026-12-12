# CampaignEquity
**Small Business Marketing Waste and Customer Acquisition Analyzer**

CampaignEquity is a privacy-first marketing intelligence web application built for small businesses and community nonprofits in partnership with the **Chicago Education Advocacy Cooperative (ChiEAC)**.

## Live Application
- **Public App URL:** https://campaignequity-dj98ax7ctnss7jsbwk8e87.streamlit.app/

## Privacy Notice
All uploaded files are processed strictly in memory for the active session and are never written to disk, a database, or logs. Personally identifiable information (names, emails, phone numbers, street addresses) is automatically stripped upon upload.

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
