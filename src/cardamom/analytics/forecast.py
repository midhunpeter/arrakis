"""Read-only forecast selection and charts for the dashboard."""

from __future__ import annotations

from itertools import groupby
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    import plotly.graph_objects as go


def select_forecast(forecast: pd.DataFrame, comparison: pd.DataFrame, horizon: int):
    """Rank passing models independently at each horizon, falling back to naive."""
    rows = []
    for h in range(1, horizon + 1):
        forecasts = forecast.loc[forecast.h.eq(h)]
        candidates = comparison.loc[
            comparison.h.eq(h)
            & comparison.status.eq("PASS")
            & comparison.model.ne("naive")
            & comparison.model.isin(forecasts.model)
        ].sort_values(
            ["skill_vs_naive_recent_3y", "skill_vs_naive_since_2020", "model"],
            ascending=[False, False, True],
        )
        model = "naive" if candidates.empty else candidates.iloc[0].model
        choice = forecasts.loc[forecasts.model.eq(model)]
        if choice.empty:
            raise ValueError(f"A naive forecast is unavailable at week {h}.")
        rows.append(choice)
    path = pd.concat(rows, ignore_index=True)
    return path.model.iloc[-1], path


def path_labels(path: pd.DataFrame) -> list[str]:
    labels = []
    for model, rows in groupby(
        path[["model", "h"]].itertuples(index=False), lambda r: r.model
    ):
        horizons = [row.h for row in rows]
        weeks = (
            str(horizons[0]) if len(horizons) == 1 else f"{horizons[0]}–{horizons[-1]}"
        )
        labels.append(f"Week{'s' if len(horizons) > 1 else ''} {weeks} · {model}")
    return labels


def forecast_figure(
    weekly: pd.DataFrame, path: pd.DataFrame, nominal: float
) -> go.Figure:
    """Display the point, residual-adjusted median and available intervals by horizon."""
    import plotly.graph_objects as go

    history = weekly.tail(104)
    last = history["price"].iloc[-1]
    figure = go.Figure()
    figure.add_scatter(
        x=history.index,
        y=history["price"].where(~history["imputed"]),
        name="Observed weekly price",
        line={"color": "#12665e"},
    )
    # Each shaded section uses consecutive weeks with bounds from the same model.
    has_bounds = path[["price_lo", "price_hi"]].notna().all(axis=1)
    first_band = True
    for (model, available), indices in groupby(
        zip(path.index, path.model, has_bounds, strict=True), lambda row: row[1:]
    ):
        segment = path.loc[[index for index, _, _ in indices]]
        if not available:
            continue
        x = segment.week_end.tolist()
        low, high = segment.price_lo.tolist(), segment.price_hi.tolist()
        if segment.h.iloc[0] == 1:
            x.insert(0, history.index[-1])
            low.insert(0, last)
            high.insert(0, last)
        figure.add_scatter(
            x=[*x, *reversed(x)],
            y=[*low, *reversed(high)],
            mode="lines",
            line={"width": 2 if len(x) == 1 else 0, "color": "#486e8c"},
            fill="toself",
            fillcolor="rgba(43, 101, 144, 0.18)",
            name=f"Nominal {nominal:.0%} historical risk band",
            legendgroup="band",
            showlegend=first_band,
            hovertext=[model] * (2 * len(x)),
            hoverinfo="text+y",
        )
        first_band = False
    switches = path.model.ne(path.model.shift()).tolist()
    figure.add_scatter(
        x=[history.index[-1], *path.week_end],
        y=[last, *path.price_point],
        customdata=["Observed", *path.model],
        text=[
            "",
            *[
                m if changed else ""
                for m, changed in zip(path.model, switches, strict=True)
            ],
        ],
        textposition="top center",
        hovertemplate="%{customdata} · ₹%{y:,.2f}/kg<extra>Model point</extra>",
        name="Model point",
        mode="lines+markers+text",
        line={"color": "#2b6590", "dash": "dash"},
    )
    if path.price_q50.notna().any():
        figure.add_scatter(
            x=path.week_end.tolist(),
            y=path.price_q50.tolist(),
            customdata=path.model.tolist(),
            hovertemplate="%{customdata} · ₹%{y:,.2f}/kg<extra>Residual-adjusted q50</extra>",
            name="Residual-adjusted q50",
            mode="lines+markers",
            line={"color": "#905522", "dash": "dot"},
        )
    figure.update_layout(
        template="plotly_white",
        yaxis_title="₹/kg",
        height=440,
        legend={"orientation": "h", "y": 1.12},
        margin={"l": 20, "r": 18, "t": 55, "b": 32},
    )
    return figure
