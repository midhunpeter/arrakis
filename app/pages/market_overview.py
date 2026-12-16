"""Render the market overview from precomputed auction data."""

from datetime import timedelta

import streamlit as st

from cardamom.analytics.chart import price_figure
from cardamom.analytics.market import market_overview
from cardamom.dashboard_data import load_overview_data


def _percent(value: float | None) -> str:
    return "—" if value is None else f"{value:+.1f}%"


st.title("Market overview")
st.caption("Indian Spices Board small-cardamom auctions")

try:
    weekly, daily, meta = load_overview_data()
except FileNotFoundError:
    st.error(
        "Dashboard data is missing. Run `uv run python -m cardamom.pipeline` to generate it."
    )
    st.stop()
except ValueError as error:
    st.error(f"Dashboard data could not be read. {error}")
    st.stop()

st.sidebar.caption(f"Data through {meta['data_through']}")
st.sidebar.caption(f"Generated {meta['generated_at']}")

overview = market_overview(weekly, daily)
price, volume, percentile = st.columns(3)
price.metric("Latest weekly price", f"₹{overview.price:,.2f}/kg", border=True)
volume.metric(
    "Last week’s sold quantity",
    "—" if overview.sold_kg is None else f"{overview.sold_kg:,.0f} kg",
    border=True,
)
percentile.metric(
    "Historical price percentile",
    f"{overview.history_percentile:.1f}%",
    help="Share of all published weekly index values at or below the latest price.",
    border=True,
)

for column, (weeks, change) in zip(
    st.columns(4), overview.changes.items(), strict=True
):
    column.metric(f"{weeks}w change", _percent(change), border=True)

high, low = st.columns(2)
high.metric(
    "Distance from 52-week high", _percent(overview.distance_from_high), border=True
)
low.metric(
    "Distance from 52-week low", _percent(overview.distance_from_low), border=True
)

st.subheader("Weekly price history")
range_column, scale_column = st.columns([4, 1], vertical_alignment="top")
first_week, last_week = weekly.index[0].date(), weekly.index[-1].date()
date_range = (first_week, last_week)
if first_week < last_week:
    date_range = range_column.slider(
        "Week ending",
        min_value=first_week,
        max_value=last_week,
        value=date_range,
        step=timedelta(weeks=1),
    )
scale = scale_column.radio("Price scale", ("Linear", "Log"), horizontal=True)
st.plotly_chart(
    price_figure(weekly, date_range, logarithmic=scale == "Log"), theme=None
)
