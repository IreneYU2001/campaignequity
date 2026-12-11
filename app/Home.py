import streamlit as st

st.set_page_config(
    page_title="CampaignEquity | Marketing Waste Analyzer",
    page_icon="📊",
    layout="wide",
)

st.title("CampaignEquity")
st.subheader("Small Business Marketing Waste and Customer Acquisition Analyzer")

st.info(
    "**Privacy Notice:** Uploaded files are processed strictly in memory for your "
    "active session only. No customer files are saved to disk, a database, or server logs."
)

st.markdown(
    """
    ### Welcome
    CampaignEquity helps small businesses and community nonprofits identify wasted advertising spend,
    compare customer acquisition costs across channels, and validate budget shifts with low-cost tests.
    """
)
