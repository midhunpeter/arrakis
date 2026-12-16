"""Simple extra benchmarks used by the evaluation harness."""

import numpy as np
import pandas as pd

from ..models.base import Forecaster


class SeasonalNaive(Forecaster):
    """Repeat the price from the same position in the 52-week cycle."""

    name = "seasonal_naive"
    period = 52

    def predict_path(self, weekly: pd.DataFrame, horizon: int) -> np.ndarray:
        last = np.log(weekly["price"].iloc[-1])
        reference = weekly["price"].where(~weekly["imputed"]).tail(self.period)
        cycle = np.full(self.period, last)
        cycle[-len(reference) :] = np.log(reference).fillna(last).to_numpy()
        return np.resize(cycle - last, horizon)


class Momentum(Forecaster):
    """Follow the sign of the last 13-week move at its average weekly pace."""

    name = "momentum"
    lookback = 13

    def predict_path(self, weekly: pd.DataFrame, horizon: int) -> np.ndarray:
        if len(weekly) <= self.lookback or weekly["imputed"].iloc[-self.lookback - 1]:
            return np.zeros(horizon)
        prices = weekly["price"].iloc[[-self.lookback - 1, -1]]
        weekly_change = np.log(prices.iloc[-1] / prices.iloc[0]) / self.lookback
        return weekly_change * np.arange(1, horizon + 1)
