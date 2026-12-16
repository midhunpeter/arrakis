"""Render weekly price volatility and major swings."""

import streamlit as st

from cardamom.analytics.diagnostic_charts import volatility_chart
from cardamom.analytics.volatility import (
    largest_weekly_moves,
    price_episodes,
    rolling_volatility,
)
from cardamom.dashboard_data import load_weekly_data

st.title("Volatility")
st.caption(
    "See how the size of weekly price moves has changed and when the index made major drawdowns or rallies."
)

try:
    weekly, meta = load_weekly_data()
except (FileNotFoundError, ValueError) as error:
    st.error(f"Weekly dashboard data is unavailable. {error}")
    st.stop()

st.sidebar.caption(f"Data through {meta['data_through']}")
st.sidebar.caption(f"Generated {meta['generated_at']}")

st.subheader("13-week volatility")
st.plotly_chart(volatility_chart(rolling_volatility(weekly)), theme=None)
st.caption(
    "The chart shows the standard deviation of 13 consecutive weekly log returns, excluding returns that touch an imputed week."
)

st.subheader("Drawdowns and rallies of at least 25%")
episodes = price_episodes(weekly)
st.dataframe(
    episodes,
    hide_index=True,
    column_config={
        "direction": "Episode",
        "start": st.column_config.DateColumn("Start"),
        "end": st.column_config.DateColumn("Extreme reached"),
        "start_price": st.column_config.NumberColumn("Start (₹/kg)", format="%.2f"),
        "end_price": st.column_config.NumberColumn("Extreme (₹/kg)", format="%.2f"),
        "change_pct": st.column_config.NumberColumn("Change (%)", format="%+.1f%%"),
        "status": "Status",
    },
)
st.caption(
    "Episodes use observed peaks and troughs and may span a data gap. A 25% reversal confirms the preceding extreme."
)

st.subheader("10 largest observed weekly moves")
st.dataframe(
    largest_weekly_moves(weekly),
    column_config={
        "_index": st.column_config.DateColumn("Week ending"),
        "previous_price": st.column_config.NumberColumn(
            "Prior week (₹/kg)", format="%.2f"
        ),
        "price": st.column_config.NumberColumn("Weekly price (₹/kg)", format="%.2f"),
        "change_pct": st.column_config.NumberColumn("Change (%)", format="%+.1f%%"),
    },
)
