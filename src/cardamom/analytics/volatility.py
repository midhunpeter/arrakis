"""Observed weekly returns and major price swings."""

import numpy as np
import pandas as pd

from .weekly import observed_prices


def rolling_volatility(weekly: pd.DataFrame) -> pd.Series:
    """Return the 13-week sample standard deviation of weekly log returns in percent."""
    return np.log(observed_prices(weekly)).diff().rolling(13).std().mul(100)


def largest_weekly_moves(weekly: pd.DataFrame) -> pd.DataFrame:
    """Rank observed, consecutive-week changes by absolute percentage move."""
    price = observed_prices(weekly)
    moves = pd.DataFrame(
        {
            "previous_price": price.shift(),
            "price": price,
            "change_pct": price.pct_change(fill_method=None).mul(100),
        }
    ).dropna()
    return moves.sort_values(
        "change_pct", key=lambda change: change.abs(), ascending=False, kind="stable"
    ).head(10)


def price_episodes(weekly: pd.DataFrame, threshold: float = 0.25) -> pd.DataFrame:
    """Find directional swings between observed extremes using percentage reversals."""
    columns = [
        "direction",
        "start",
        "end",
        "start_price",
        "end_price",
        "change_pct",
        "status",
    ]
    observed = iter(observed_prices(weekly).dropna().items())
    first = next(observed, None)
    if first is None:
        return pd.DataFrame(columns=columns)

    high = low = pivot = extreme = first
    direction = None
    episodes = []
    for point in observed:
        _, price = point
        if direction is None:
            if price >= low[1] * (1 + threshold):
                pivot, extreme, direction = low, point, "Rally"
            elif price <= high[1] * (1 - threshold):
                pivot, extreme, direction = high, point, "Drawdown"
            else:
                high = max(high, point, key=lambda item: item[1])
                low = min(low, point, key=lambda item: item[1])
            continue

        rising = direction == "Rally"
        if (rising and price > extreme[1]) or (not rising and price < extreme[1]):
            extreme = point
            continue
        reversed_direction = (
            price <= extreme[1] * (1 - threshold)
            if rising
            else price >= extreme[1] * (1 + threshold)
        )
        if reversed_direction:
            episodes.append((direction, *pivot, *extreme, "Confirmed"))
            pivot, extreme = extreme, point
            direction = "Drawdown" if rising else "Rally"
    if direction is not None:
        episodes.append((direction, *pivot, *extreme, "Ongoing"))
    return pd.DataFrame(
        [
            (
                direction,
                start,
                end,
                start_price,
                end_price,
                (end_price / start_price - 1) * 100,
                status,
            )
            for direction, start, start_price, end, end_price, status in episodes
        ],
        columns=columns,
    )
