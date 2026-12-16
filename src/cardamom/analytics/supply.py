"""Descriptive relationships between weekly supply and later prices."""

from dataclasses import dataclass

import pandas as pd

from .weekly import observed_prices

HORIZON = 4
CORRELATION_WEEKS = 52
MIN_CORRELATION_PAIRS = 26


@dataclass(frozen=True)
class SupplyAnalysis:
    weekly_supply: pd.DataFrame
    forward_pairs: pd.DataFrame
    rolling_correlation: pd.Series


def supply_analysis(weekly: pd.DataFrame) -> SupplyAnalysis:
    """Summarize supply and date rolling Pearson correlations by outcome availability."""
    price = observed_prices(weekly)
    supply = weekly[["qty_arrived", "qty_sold"]].where(~weekly["imputed"], axis=0)
    sell_through = supply["qty_sold"].div(
        supply["qty_arrived"].where(supply["qty_arrived"].gt(0))
    )
    supply = supply.assign(sell_through_pct=sell_through * 100)

    # All five weekly observations, including both endpoints, must be observed.
    full_window = (
        price.notna().rolling(HORIZON + 1).sum().shift(-HORIZON).eq(HORIZON + 1)
    )
    forward_change = (price.shift(-HORIZON).div(price) - 1).where(full_window) * 100
    pairs = pd.DataFrame(
        {
            "sell_through_pct": supply["sell_through_pct"],
            "forward_change_pct": forward_change,
        }
    )
    realized = pairs.shift(HORIZON)
    correlation = (
        realized["sell_through_pct"]
        .rolling(CORRELATION_WEEKS, min_periods=MIN_CORRELATION_PAIRS)
        .corr(realized["forward_change_pct"])
        .where(price.notna())
    )
    return SupplyAnalysis(supply, pairs.dropna(), correlation)
