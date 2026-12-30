"""Construct forecasters by name."""

from __future__ import annotations

from .base import Forecaster
from .baselines import Drift, Naive
from .foundation import Chronos
from .lightgbm import LightGBM, QuantileLightGBM
from .ml import DirectRegression, Ensemble, _gbm, _ridge
from .statistical import StatisticalForecaster


def get_models(names: list[str]) -> list[Forecaster]:
    registry = {
        "naive": lambda: Naive(),
        "drift": lambda: Drift(),
        "ridge": lambda: DirectRegression("ridge", _ridge),
        "gbm": lambda: DirectRegression("gbm", _gbm),
        "lgbm": LightGBM,
        "lgbm_quantile": QuantileLightGBM,
        "ensemble": lambda: Ensemble(
            [DirectRegression("ridge", _ridge), DirectRegression("gbm", _gbm)]
        ),
        "chronos": lambda: Chronos(),
        # Frozen after the 2019 walk-forward selection, before either report window.
        "ets": lambda: StatisticalForecaster("ets", season_length=1),
        "arima": lambda: StatisticalForecaster("arima", season_length=1),
        "theta": lambda: StatisticalForecaster("theta", season_length=1),
    }
    unknown = [n for n in names if n not in registry]
    if unknown:
        raise ValueError(f"Unknown model(s) {unknown}; choose from {sorted(registry)}")
    return [registry[n]() for n in names]
