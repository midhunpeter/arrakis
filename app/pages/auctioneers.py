"""Render comparisons and recorded activity across auctioneers."""

import streamlit as st

from cardamom.analytics.auctioneers import (
    auctioneer_activity,
    auctioneer_premiums,
    auctioneer_volume_shares,
)
from cardamom.analytics.diagnostic_charts import (
    auctioneer_activity_chart,
    auctioneer_share_chart,
)
from cardamom.dashboard_data import load_auctioneer_data

st.title("Auctioneers")
st.caption(
    "Compare auctioneer prices against the same-day market and see how sales participation has changed."
)

try:
    auctions, meta = load_auctioneer_data()
except (FileNotFoundError, ValueError) as error:
    st.error(f"Auctioneer data is unavailable. {error}")
    st.stop()

st.sidebar.caption(f"Data through {meta['data_through']}")
st.sidebar.caption(f"Generated {meta['generated_at']}")

st.subheader("Average price premium or discount")
st.caption(
    "Daily percentage differences are averaged across days with at least three auctioneers with valid sales. The market average uses sold quantity capped at arrivals."
)
st.dataframe(
    auctioneer_premiums(auctions),
    hide_index=True,
    column_order=["auctioneer", "premium_pct", "eligible_days"],
    column_config={
        "auctioneer": "Auctioneer",
        "premium_pct": st.column_config.NumberColumn(
            "Average premium (%)", format="%+.2f%%"
        ),
        "eligible_days": st.column_config.NumberColumn("Eligible days"),
    },
)

st.subheader("Share of annual auction volume")
st.plotly_chart(auctioneer_share_chart(auctioneer_volume_shares(auctions)), theme=None)
st.caption("Annual shares use the capped sold quantity of valid auctions.")

st.subheader("First and last recorded auctions")
st.plotly_chart(auctioneer_activity_chart(auctioneer_activity(auctions)), theme=None)
