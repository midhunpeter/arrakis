"""Construct forecasters by name."""

from __future__ import annotations

from .base import Forecaster
from .baselines import Drift, Naive
from .foundation import Chronos
from .ml import DirectRegression, Ensemble, _gbm, _ridge


def get_models(names: list[str]) -> list[Forecaster]:
    registry = {
        "naive": lambda: Naive(),
        "drift": lambda: Drift(),
        "ridge": lambda: DirectRegression("ridge", _ridge),
        "gbm": lambda: DirectRegression("gbm", _gbm),
        "ensemble": lambda: Ensemble(
            [DirectRegression("ridge", _ridge), DirectRegression("gbm", _gbm)]
        ),
        "chronos": lambda: Chronos(),
    }
    unknown = [n for n in names if n not in registry]
    if unknown:
        raise ValueError(f"Unknown model(s) {unknown}; choose from {sorted(registry)}")
    return [registry[n]() for n in names]
