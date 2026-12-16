"""Descriptive seasonality summaries of observed auction weeks."""

from dataclasses import dataclass

import pandas as pd

from .weekly import observed_prices


@dataclass(frozen=True)
class Seasonality:
    year_overlay: pd.DataFrame
    monthly_price_by_year: pd.DataFrame
    monthly_deviation_pct: pd.Series
    seasonal_spread_pct: float | None
    annual_spread_pct: float | None

    @property
    def weak_relative_to_annual(self) -> bool:
        return (
            self.seasonal_spread_pct is not None
            and self.annual_spread_pct is not None
            and 2 * self.seasonal_spread_pct < self.annual_spread_pct
        )


def seasonality(weekly: pd.DataFrame) -> Seasonality:
    """Align ISO weeks, summarize calendar months, and compare seasonal and annual variation."""
    price = observed_prices(weekly)
    iso = price.index.isocalendar()
    overlay = price.to_frame().assign(year=iso["year"], week=iso["week"])
    heatmap = (
        price.groupby([price.index.year, price.index.month])
        .mean()
        .unstack()
        .reindex(columns=range(1, 13))
    )

    # Wait for a full 52-week grid, then average the observed values in that window.
    trailing_mean = price.rolling(52, min_periods=1).mean().iloc[51:]
    deviation = (price.div(trailing_mean) - 1) * 100
    month_effect = deviation.groupby(deviation.index.month).mean().reindex(range(1, 13))
    annual = price.groupby(price.index.year)
    complete_years = [
        year
        for year, count in annual.size().items()
        if count == len(pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="W-SUN"))
    ]
    annual_means = annual.mean().reindex(complete_years).dropna()
    seasonal_spread = (
        float(month_effect.std(ddof=0)) if month_effect.count() == 12 else None
    )
    annual_spread = (
        float(100 * annual_means.std(ddof=0) / annual_means.mean())
        if len(annual_means) >= 2
        else None
    )
    return Seasonality(overlay, heatmap, month_effect, seasonal_spread, annual_spread)
