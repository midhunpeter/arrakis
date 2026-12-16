"""Pure calculations for the market overview."""

from dataclasses import dataclass

import pandas as pd

CHANGE_WEEKS = (1, 4, 13, 52)


@dataclass(frozen=True)
class MarketOverview:
    price: float
    changes: dict[int, float | None]
    distance_from_high: float | None
    distance_from_low: float | None
    history_percentile: float
    sold_kg: float | None


def _percent_change(current: float, reference: float) -> float | None:
    if pd.isna(reference) or reference <= 0:
        return None
    return (current / reference - 1) * 100


def market_overview(weekly: pd.DataFrame, daily: pd.DataFrame) -> MarketOverview:
    """Summarize the latest published week and all available weekly history."""
    prices = weekly["price"]
    last_week = prices.index[-1]
    current = float(prices.iloc[-1])
    changes = {
        weeks: _percent_change(
            current, prices.get(last_week - pd.Timedelta(weeks=weeks), float("nan"))
        )
        for weeks in CHANGE_WEEKS
    }
    year = prices.loc[last_week - pd.Timedelta(weeks=51) : last_week]
    enough_history = year.count() == 52
    history = prices.dropna()
    sold = daily.loc[
        (daily.index > last_week - pd.Timedelta(days=7)) & (daily.index <= last_week),
        "qty_sold",
    ].sum(min_count=1)
    return MarketOverview(
        price=current,
        changes=changes,
        distance_from_high=_percent_change(current, year.max())
        if enough_history
        else None,
        distance_from_low=_percent_change(current, year.min())
        if enough_history
        else None,
        history_percentile=float(history.le(current).mean() * 100),
        sold_kg=None if pd.isna(sold) else float(sold),
    )


def weekly_price_history(weekly: pd.DataFrame) -> pd.DataFrame:
    """Add trailing averages before the chart's date filter is applied."""
    prices = weekly["price"]
    return weekly.assign(
        average_8w=prices.rolling(8).mean(),
        average_26w=prices.rolling(26).mean(),
    )
