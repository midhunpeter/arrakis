"""Plotly figures for the seasonality, volatility, and supply pages."""

from calendar import month_abbr

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .seasonality import Seasonality
from .supply import SupplyAnalysis

COLORS = ["#12665e", "#a55419", "#6a54a2", "#2b6590", "#98546b", "#787233"]
MONTHS = list(month_abbr)[1:]


def _style(figure: go.Figure, height: int = 330) -> go.Figure:
    return figure.update_layout(
        template="plotly_white",
        height=height,
        margin={"l": 16, "r": 14, "t": 32, "b": 14},
        font={"color": "#263835"},
        legend={"orientation": "h", "y": 1.03},
    )


def seasonality_charts(report: Seasonality) -> tuple[go.Figure, go.Figure, go.Figure]:
    overlay = report.year_overlay.assign(year=report.year_overlay["year"].astype(str))
    year_lines = px.line(
        overlay,
        x="week",
        y="price",
        color="year",
        labels={"week": "ISO week of year", "price": "₹/kg", "year": "ISO year"},
        color_discrete_sequence=COLORS
        + ["#68847e", "#516174", "#a8704b", "#794571", "#42715a", "#636361"],
    )
    year_lines.update_xaxes(range=[1, 53])
    heatmap = go.Figure(
        go.Heatmap(
            x=MONTHS,
            y=report.monthly_price_by_year.index,
            z=report.monthly_price_by_year.to_numpy(),
            colorscale=[[0, "#eef5f1"], [0.5, "#68a395"], [1, "#124f49"]],
            colorbar={"title": "₹/kg"},
            hoverongaps=False,
            hovertemplate="%{x} %{y}<br>₹%{z:,.0f}/kg<extra></extra>",
        )
    )
    heatmap.update_yaxes(dtick=1)

    deviation = report.monthly_deviation_pct
    deviations = go.Figure(
        go.Bar(
            x=MONTHS,
            y=deviation,
            marker_color=[
                "#12665e" if value >= 0 else "#a55419" for value in deviation
            ],
            hovertemplate="%{x}<br>%{y:+.1f}%<extra></extra>",
        )
    )
    deviations.update_yaxes(title="Deviation (%)", ticksuffix="%")
    return _style(year_lines, 390), _style(heatmap, 360), _style(deviations, 300)


def volatility_chart(volatility: pd.Series) -> go.Figure:
    line = px.line(
        x=volatility.index,
        y=volatility,
        labels={"x": "Week ending", "y": "Volatility (%)"},
        color_discrete_sequence=COLORS,
    )
    line.update_yaxes(ticksuffix="%")
    return _style(line)


def supply_charts(
    report: SupplyAnalysis,
) -> tuple[go.Figure, go.Figure, go.Figure, go.Figure]:
    supply = report.weekly_supply
    volume = px.line(
        supply.rename(columns={"qty_arrived": "Arrived", "qty_sold": "Sold"}),
        x=supply.index,
        y=["Arrived", "Sold"],
        labels={"x": "Week ending", "value": "Quantity (kg)", "variable": "Quantity"},
        color_discrete_sequence=COLORS,
    )
    ratio = px.line(
        supply,
        x=supply.index,
        y="sell_through_pct",
        labels={"x": "Week ending", "sell_through_pct": "Sell-through (%)"},
        color_discrete_sequence=COLORS,
    )
    ratio.add_hline(y=100, line_dash="dot", line_color="#788985")
    ratio.update_yaxes(ticksuffix="%")
    scatter = px.scatter(
        report.forward_pairs,
        x="sell_through_pct",
        y="forward_change_pct",
        labels={
            "sell_through_pct": "Sell-through (%)",
            "forward_change_pct": "Next 4-week price change (%)",
        },
        color_discrete_sequence=COLORS,
    )
    scatter.update_traces(marker={"opacity": 0.52, "size": 6})
    scatter.update_xaxes(ticksuffix="%")
    scatter.update_yaxes(ticksuffix="%")

    correlation = report.rolling_correlation
    rolling = px.line(
        x=correlation.index,
        y=correlation,
        labels={"x": "Outcome week", "y": "Pearson r"},
        color_discrete_sequence=COLORS,
    )
    rolling.add_hline(y=0, line_dash="dot", line_color="#788985")
    rolling.update_yaxes(range=[-1, 1])
    return _style(volume), _style(ratio, 280), _style(scatter), _style(rolling)


def auctioneer_share_chart(shares: pd.DataFrame) -> go.Figure:
    figure = px.area(
        shares,
        x="year",
        y="share_pct",
        color="auctioneer",
        line_group="auctioneer_raw",
        labels={
            "year": "Calendar year",
            "share_pct": "Volume share",
            "auctioneer": "Auctioneer",
        },
        color_discrete_sequence=px.colors.qualitative.Alphabet,
    )
    figure.update_xaxes(dtick=1)
    figure.update_yaxes(range=[0, 100], ticksuffix="%")
    return _style(figure, 470)


def auctioneer_activity_chart(activity: pd.DataFrame) -> go.Figure:
    dates, names = [], []
    for row in activity.itertuples(index=False):
        dates.extend([row.first_date, row.last_date, None])
        names.extend([row.auctioneer_raw, row.auctioneer_raw, None])
    figure = go.Figure(
        go.Scatter(
            x=dates,
            y=names,
            mode="lines",
            line={"color": COLORS[0], "width": 2},
            hoverinfo="skip",
            showlegend=False,
        )
    )
    for column, label, color in [
        ("first_date", "First auction", COLORS[0]),
        ("last_date", "Last auction", COLORS[1]),
    ]:
        figure.add_scatter(
            x=activity[column],
            y=activity["auctioneer_raw"],
            text=activity["auctioneer"],
            mode="markers",
            marker={"color": color, "size": 7},
            name=label,
            hovertemplate="%{text}<br>%{x|%Y-%m-%d}<extra>" + label + "</extra>",
        )
    figure.update_yaxes(
        tickvals=activity["auctioneer_raw"],
        ticktext=activity["auctioneer"],
        autorange="reversed",
    )
    return _style(figure, max(320, 105 + 22 * len(activity)))
