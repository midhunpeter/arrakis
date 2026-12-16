"""StatsForecast adapters for the weekly log-price index."""

import numpy as np
import pandas as pd

from .base import Forecaster

WEEKLY_SEASON = 52


class StatisticalForecaster(Forecaster):
    def __init__(
        self,
        name: str,
        season_length: int = WEEKLY_SEASON,
        *,
        arima_method: str = "CSS-ML",
    ):
        self.name = name
        self.season_length = season_length
        self.arima_method = arima_method

    def _parameters(self, period: int) -> dict:
        if self.name == "ets":
            return {"season_length": period, "model": "ANA" if period > 1 else "ANN"}
        if self.name == "arima":
            return {
                "season_length": period,
                "order": (1, 1, 0),
                "seasonal_order": (0, int(period > 1), 0),
                "include_mean": False,
                "method": self.arima_method,
            }
        return {"season_length": period, "decomposition_type": "additive"}

    @property
    def trial_parameters(self) -> dict:
        return self._parameters(self.season_length)

    def predict_path(self, weekly: pd.DataFrame, horizon: int) -> np.ndarray:
        try:
            from statsforecast.models import ARIMA, AutoETS, Theta
        except ModuleNotFoundError as error:
            if error.name != "statsforecast":
                raise
            raise ModuleNotFoundError(
                "StatsForecast is required for ets, arima, and theta. Install the model-bakeoff extra."
            ) from error

        period = self.season_length if len(weekly) >= 2 * self.season_length else 1
        estimator = {"ets": AutoETS, "arima": ARIMA, "theta": Theta}[self.name]
        log_prices = np.log(weekly["price"].to_numpy(dtype=float))
        fitted = estimator(**self._parameters(period)).fit(log_prices)
        return (
            np.asarray(fitted.predict(h=horizon)["mean"], dtype=float) - log_prices[-1]
        )
