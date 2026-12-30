"""Observed market signals on the Sunday-ending weekly grid."""

from math import isclose

import pandas as pd

from .. import config
from .volatility import rolling_volatility
from .weekly import observed_prices

MIN_PRIOR = 52
MOVE_LIMIT = 0.08


def market_alerts(weekly: pd.DataFrame, cutoff: pd.Timestamp) -> dict[str, str]:
    """Return triggered rule IDs and preview text using weeks through cutoff."""
    history = weekly.loc[:cutoff].asfreq(config.WEEK_FREQ)
    if len(history) < 2 or history.index[-1] != cutoff:
        return {}
    history = history.assign(imputed=history.imputed.ne(False))
    prices = observed_prices(history)
    previous, current = prices.iloc[-2:]
    alerts = {}
    if pd.notna(previous) and pd.notna(current):
        move = current / previous - 1
        if abs(move) > MOVE_LIMIT and not isclose(abs(move), MOVE_LIMIT, rel_tol=1e-12):
            alerts["weekly_move"] = f"Weekly price moved {move:+.2%}."

        prior_prices = prices.iloc[:-1].dropna()
        if len(prior_prices) >= MIN_PRIOR:
            threshold = prior_prices.quantile(0.90)
            if previous <= threshold < current:
                alerts["price_crossing"] = (
                    f"Price crossed above the prior 90th percentile of ₹{threshold:,.2f}/kg."
                )

    volatility = rolling_volatility(history)
    current_vol = volatility.iloc[-1]
    prior_vol = volatility.iloc[:-1].dropna()
    if pd.notna(current_vol) and len(prior_vol) >= MIN_PRIOR:
        threshold = prior_vol.quantile(0.80)
        if current_vol > threshold:
            alerts["high_volatility"] = (
                f"13-week volatility of {current_vol:.2f}% exceeded its prior "
                f"80th percentile of {threshold:.2f}%."
            )
    return alerts
