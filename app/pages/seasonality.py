"""Render the seasonal patterns of the published price index."""

import streamlit as st

from cardamom.analytics.diagnostic_charts import seasonality_charts
from cardamom.analytics.seasonality import seasonality
from cardamom.dashboard_data import load_weekly_data

st.title("Seasonality")
st.caption(
    "Compare how prices move through the calendar year and how those patterns vary across years."
)

try:
    weekly, meta = load_weekly_data()
except (FileNotFoundError, ValueError) as error:
    st.error(f"Weekly dashboard data is unavailable. {error}")
    st.stop()

st.sidebar.caption(f"Data through {meta['data_through']}")
st.sidebar.caption(f"Generated {meta['generated_at']}")

report = seasonality(weekly)
seasonal, annual = report.seasonal_spread_pct, report.annual_spread_pct
if seasonal is not None and annual is not None:
    if report.weak_relative_to_annual:
        st.info(
            f"Seasonality is weak relative to year-to-year price shifts. Monthly deviations vary by {seasonal:.1f}% and annual means by {annual:.1f}% on the measures below."
        )
    else:
        st.info(
            f"Monthly deviations vary by {seasonal:.1f}% and annual means by {annual:.1f}% on the measures below."
        )
    st.caption(
        "The comparison uses the standard deviation of the 12 monthly deviations and the standard deviation of complete-year mean prices as a share of their average. Seasonal variation is described as weak when its spread is less than half the annual spread."
    )

overlay, heatmap, deviations = seasonality_charts(report)
st.subheader("Weekly prices by ISO year")
st.plotly_chart(overlay, theme=None)

st.subheader("Average weekly price by calendar month and year")
st.plotly_chart(heatmap, theme=None)

st.subheader("Average deviation from the trailing 52-week mean")
st.plotly_chart(deviations, theme=None)
st.caption(
    "Imputed weeks are omitted from all three charts and from the trailing mean."
)
