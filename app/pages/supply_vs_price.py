"""Render weekly supply and its descriptive relationship with later prices."""

import streamlit as st

from cardamom.analytics.diagnostic_charts import supply_charts
from cardamom.analytics.supply import supply_analysis
from cardamom.dashboard_data import load_weekly_data

st.title("Supply vs price")
st.caption(
    "Track arrivals and sales, then see how sell-through has been associated with the next four weeks of price changes."
)

try:
    weekly, meta = load_weekly_data()
except (FileNotFoundError, ValueError) as error:
    st.error(f"Weekly dashboard data is unavailable. {error}")
    st.stop()

st.sidebar.caption(f"Data through {meta['data_through']}")
st.sidebar.caption(f"Generated {meta['generated_at']}")

volume, ratio, scatter, correlation = supply_charts(supply_analysis(weekly))
st.subheader("Weekly arrivals and quantity sold")
st.plotly_chart(volume, theme=None)

st.subheader("Sell-through")
st.plotly_chart(ratio, theme=None)
st.caption(
    "Sell-through is sold quantity divided by arrivals. Values above 100% reflect reported source quantities."
)

st.subheader("Sell-through and next 4-week price change")
st.caption(
    "Descriptive association only. Imputed weeks and four-week intervals that cross them are excluded."
)
st.plotly_chart(scatter, theme=None)

st.subheader("52-week rolling correlation")
st.plotly_chart(correlation, theme=None)
st.caption(
    "Each Pearson correlation is dated when the four-week outcomes are known and uses at least 26 eligible pairs."
)
