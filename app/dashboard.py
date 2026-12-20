"""Entry point for the cardamom dashboard."""

import streamlit as st

st.set_page_config(page_title="Cardamom market", page_icon="🌿", layout="wide")

st.navigation(
    [
        st.Page("pages/market_overview.py", title="Market overview", default=True),
        st.Page("pages/forecast.py", title="Forecast"),
        st.Page("pages/seasonality.py", title="Seasonality"),
        st.Page("pages/volatility.py", title="Volatility"),
        st.Page("pages/supply_vs_price.py", title="Supply vs price"),
        st.Page("pages/auctioneers.py", title="Auctioneers"),
        st.Page("pages/data_quality.py", title="Data quality"),
    ]
).run()
