"""Render the pipeline quality report and imputed weekly observations."""

import streamlit as st

from cardamom.analytics.data_quality import (
    FILTER_FIELDS,
    quality_report_view,
    quality_totals,
)
from cardamom.dashboard_data import load_quality_report, load_weekly_data

SECTION_LABELS = {
    "summary": "Summary",
    "repairs": "Numeric repairs",
    "imputed_ranges": "Imputed ranges",
    "auctioneers": "Auctioneer coverage",
}
FILTER_LABELS = {
    "metric": "Metric",
    "field": "Repaired field",
    "status": "Mapping status",
}

st.title("Data quality")
st.caption(
    "Inspect source issues, numeric repairs, auctioneer coverage, and gaps filled in the weekly index."
)

try:
    weekly, meta = load_weekly_data()
    report = load_quality_report()
except (FileNotFoundError, ValueError) as error:
    st.error(f"Data-quality artifacts are unavailable. {error}")
    st.stop()

st.sidebar.caption(f"Data through {meta['data_through']}")
st.sidebar.caption(f"Generated {meta['generated_at']}")

repaired_values, imputed_weeks = quality_totals(report, weekly)
repairs, gaps = st.columns(2)
repairs.metric("Repaired source values", repaired_values, border=True)
gaps.metric("Imputed weeks", len(imputed_weeks), border=True)

st.subheader("Quality report")
section_column, filter_column = st.columns(2)
section = section_column.selectbox(
    "Report section", list(SECTION_LABELS), format_func=SECTION_LABELS.__getitem__
)
view = quality_report_view(report, section)
if field := FILTER_FIELDS.get(section):
    selected = filter_column.selectbox(
        FILTER_LABELS[field],
        [None, *sorted(view[field].dropna().unique())],
        format_func=lambda value: "All" if value is None else value,
    )
    view = quality_report_view(report, section, selected)
st.dataframe(view, hide_index=True)

st.subheader("Imputed weeks")
st.dataframe(
    imputed_weeks,
    hide_index=True,
    column_config={
        "week_end": st.column_config.DateColumn("Week ending"),
        "price": st.column_config.NumberColumn(
            "Interpolated price (₹/kg)", format="%.2f"
        ),
    },
)
