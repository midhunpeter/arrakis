"""Build the overview chart from the published weekly series."""

from datetime import date

import pandas as pd
import plotly.graph_objects as go

from .market import weekly_price_history

PRICE_COLOR = "#12665e"


def _imputed_segments(display: pd.DataFrame) -> tuple[list, list]:
    """Join each imputed run to its observed neighbors within the visible range."""
    imputed = display["imputed"]
    runs = imputed.ne(imputed.shift(fill_value=False)).cumsum()
    dates, prices = [], []
    for _, gap in display.loc[imputed].groupby(runs):
        start = display.index.get_loc(gap.index[0])
        end = display.index.get_loc(gap.index[-1])
        segment = display.iloc[max(0, start - 1) : end + 2]
        dates.extend([*segment.index.to_pydatetime(), None])
        prices.extend([*segment["price"], None])
    return dates, prices


def price_figure(
    weekly: pd.DataFrame, date_range: tuple[date, date], logarithmic: bool = False
) -> go.Figure:
    """Plot index, moving averages, auction range, and imputed segments."""
    start, end = map(pd.Timestamp, date_range)
    display = weekly_price_history(weekly).loc[start:end]
    dates = display.index.to_pydatetime().tolist()
    band_available = display["price_min"].gt(0) & display["price_max"].ge(
        display["price_min"]
    )
    figure = go.Figure()
    figure.add_scatter(
        x=dates,
        y=display["price_min"].where(band_available).tolist(),
        mode="lines",
        line={"width": 0},
        showlegend=False,
        hoverinfo="skip",
    )
    figure.add_scatter(
        x=dates,
        y=display["price_max"].where(band_available).tolist(),
        mode="lines",
        line={"width": 0},
        fill="tonexty",
        fillcolor="rgba(18, 102, 94, 0.14)",
        name="Auction min–max",
        hoverinfo="skip",
    )
    figure.add_scatter(
        x=dates,
        y=display["price"].where(~display["imputed"]).tolist(),
        mode="lines",
        line={"color": PRICE_COLOR, "width": 2.5},
        name="Weekly price",
    )
    gap_dates, gap_prices = _imputed_segments(display)
    figure.add_scatter(
        x=gap_dates,
        y=gap_prices,
        mode="lines+markers",
        marker={"size": 4},
        line={"color": PRICE_COLOR, "width": 2, "dash": "dot"},
        name="Imputed weeks",
    )
    for weeks, color in [(8, "#a55419"), (26, "#6a54a2")]:
        figure.add_scatter(
            x=dates,
            y=display[f"average_{weeks}w"].tolist(),
            mode="lines",
            line={"color": color, "width": 1.6},
            name=f"{weeks}-week average",
        )
    figure.update_layout(
        template="plotly_white",
        height=500,
        margin={"l": 20, "r": 18, "t": 62, "b": 32},
        font={"color": "#263835"},
        legend={"orientation": "h", "y": 1.04},
        hovermode="x unified",
        xaxis={"title": None, "showgrid": False},
        yaxis={
            "title": "₹/kg",
            "type": "log" if logarithmic else "linear",
            "gridcolor": "#e5eceb",
            "tickformat": ",.0f",
        },
    )
    return figure
