"""Render the precomputed headline forecast and its evaluation."""

import pandas as pd
import streamlit as st

from cardamom.analytics.forecast import forecast_figure, path_labels, select_forecast
from cardamom.config import BACKTEST_WINDOWS
from cardamom.dashboard_data import load_forecast_data

st.title("Forecast")
st.caption("Explore weekly cardamom price forecasts and compare each model with naive.")

try:
    weekly, meta, forecast, comparison = load_forecast_data()
except (FileNotFoundError, ValueError, TypeError) as error:
    st.warning(f"Forecast artifacts are unavailable or stale. {error}")
    st.stop()

st.sidebar.caption(f"Data through {meta['data_through']}")
st.sidebar.caption(f"Generated {meta['generated_at']}")
if meta.get("run_id"):
    st.sidebar.caption(f"Run {meta['run_id']}")
else:
    st.caption("Historical snapshot · some evaluation details are unavailable.")

horizon = st.select_slider(
    "Weeks ahead",
    options=sorted(forecast["h"].unique()),
    value=int(forecast["h"].min()),
)
try:
    model, path = select_forecast(forecast, comparison, horizon)
except ValueError as error:
    st.warning(str(error))
    st.stop()

if model == "naive":
    st.badge("no demonstrated edge, showing naive + risk band", color="gray")
else:
    st.badge(f"{model} · model beats naive", color="green")
st.caption(" · ".join(path_labels(path)))

point = path.iloc[-1]
nominal = meta["nominal_coverage"]
price, median, probability = st.columns(3)
price.metric("Model point", f"₹{point.price_point:,.2f}/kg", border=True)
median.metric(
    "Residual-adjusted q50",
    f"₹{point.price_q50:,.2f}/kg" if pd.notna(point.price_q50) else "Unavailable",
    border=True,
)
probability.metric(
    "P(price up)",
    f"{point.p_up:.1%}" if pd.notna(point.p_up) else "Unavailable",
    border=True,
)
if pd.notna(point.p_up_lo) and pd.notna(point.p_up_hi):
    probability.caption(
        f"Approximate 95% range {point.p_up_lo:.1%} to {point.p_up_hi:.1%}"
    )

if path[["price_lo", "price_hi"]].isna().any(axis=1).any():
    st.warning("Historical risk bounds are unavailable for one or more plotted weeks.")
if pd.notna(point.price_lo) and pd.notna(point.price_hi):
    st.caption(
        f"Nominal {nominal:.0%} historical risk range at week {horizon} · ₹{point.price_lo:,.2f}–₹{point.price_hi:,.2f}/kg"
    )

st.plotly_chart(forecast_figure(weekly, path, nominal), theme=None)
st.info(
    "**How to read this**\n\n"
    "The band shows historical forecast error ranges and cannot guarantee a future price. "
    "The residual-adjusted q50 adds the median historical log error to the model forecast before converting to ₹/kg. "
    "P(price up) is the share of historical error scenarios ending above the latest price. "
    "Its 95% range is approximate because historical errors can overlap."
)

st.subheader(f"Coverage at week {horizon} · {model}")
st.caption(f"Nominal target {nominal:.0%} · promotion range 75–85% in each window")
table = comparison.loc[comparison.h.eq(horizon)]
selected = table.loc[table.model.eq(model)].iloc[0]
outside = []
for window, column in zip(
    BACKTEST_WINDOWS, st.columns(len(BACKTEST_WINDOWS)), strict=True
):
    coverage = selected[f"coverage_80_{window}"]
    column.metric(
        window, f"{coverage:.1%} observed" if pd.notna(coverage) else "Unavailable"
    )
    labels = [
        ("calibration errors", selected[f"calibration_n_{window}"]),
        ("scored forecasts", selected[f"scored_n_{window}"]),
        ("forecasts with bands", selected[f"interval_n_{window}"]),
    ]
    column.caption(
        " · ".join(
            f"{label} {int(n) if pd.notna(n) else 'unavailable'}" for label, n in labels
        )
    )
    if pd.notna(coverage) and not 0.75 <= coverage <= 0.85:
        outside.append(f"{window} ({coverage:.2%})")

if outside:
    st.warning(f"Observed coverage is outside 75–85% for {' and '.join(outside)}.")

st.subheader("Model comparison")
column_config = {"model": "Model", "status": "Gate"}
column_order = ["model", "status"]
for window, label in zip(BACKTEST_WINDOWS, ("Recent", "Since 2020"), strict=True):
    for field, title in [
        ("skill_vs_naive", "skill"),
        ("dm_pvalue", "DM p"),
        ("coverage_80", "coverage"),
        ("calibration_n", "calibration"),
        ("scored_n", "scored"),
        ("interval_n", "with bands"),
    ]:
        field_name = f"{field}_{window}"
        column_order.append(field_name)
        formatting = (
            {"format": "percent"} if field in {"skill_vs_naive", "coverage_80"} else {}
        )
        column_config[field_name] = st.column_config.NumberColumn(
            f"{label} {title}", **formatting
        )
st.dataframe(
    table, hide_index=True, column_order=column_order, column_config=column_config
)
