"""Naive and drift price forecasts."""

from __future__ import annotations

import numpy as np

from .base import Forecaster


class Naive(Forecaster):
    """Random walk: the price next week is this week's price. The bar every model must beat."""

    name = "naive"

    def predict_path(self, weekly, horizon):
        return np.zeros(horizon)


class Drift(Forecaster):
    """Random walk plus the average weekly log change of the last `window` weeks."""

    name = "drift"

    def __init__(self, window: int = 52):
        self.window = window

    def predict_path(self, weekly, horizon):
        lp = np.log(weekly["price"])
        mu = lp.diff().tail(self.window).mean()
        return mu * np.arange(1, horizon + 1)
