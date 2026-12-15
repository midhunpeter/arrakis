"""Forecasters. All share one interface:

    predict_path(weekly, horizon) -> np.ndarray of length `horizon`
        cumulative log-price change from the last observed week, h = 1..horizon.

Working in log changes keeps every model comparable and makes prices positive.
The learned models use the *direct* strategy: one model per horizon, so errors do
not compound the way recursive one-step forecasts do.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


class Forecaster:
    name = "base"

    def predict_path(
        self, weekly: pd.DataFrame, horizon: int
    ) -> np.ndarray:  # pragma: no cover
        raise NotImplementedError
