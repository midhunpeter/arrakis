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
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import build_features


class Forecaster:
    name = "base"

    def predict_path(self, weekly: pd.DataFrame, horizon: int) -> np.ndarray:  # pragma: no cover
        raise NotImplementedError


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


class DirectRegression(Forecaster):
    """One regressor per horizon on leak-free features, target = log(P[t+h]/P[t])."""

    def __init__(self, name: str, make_estimator):
        self.name = name
        self.make_estimator = make_estimator

    def predict_path(self, weekly, horizon):
        feats = build_features(weekly)
        lp = np.log(weekly["price"])
        imp = weekly["imputed"].astype(float)
        x_last = feats.iloc[[-1]].fillna(0.0)
        out = np.zeros(horizon)
        for h in range(1, horizon + 1):
            y = lp.shift(-h) - lp
            ok = y.notna() & feats.notna().all(axis=1) & ((imp + imp.shift(-h)) == 0)
            if ok.sum() < 60:                      # too little history -> fall back to random walk
                continue
            est = self.make_estimator()
            est.fit(feats[ok], y[ok])
            out[h - 1] = float(est.predict(x_last)[0])
        return out


def _ridge():
    return make_pipeline(StandardScaler(), Ridge(alpha=30.0))


def _gbm():
    return HistGradientBoostingRegressor(
        loss="squared_error", max_depth=3, learning_rate=0.05, max_iter=120,
        min_samples_leaf=25, l2_regularization=1.0, random_state=0,
    )


class Ensemble(Forecaster):
    """Simple average of component forecasts (usually more stable than any one model)."""

    def __init__(self, members: list[Forecaster], name: str = "ensemble"):
        self.members, self.name = members, name

    def predict_path(self, weekly, horizon):
        return np.mean([m.predict_path(weekly, horizon) for m in self.members], axis=0)


class Chronos(Forecaster):
    """Optional: Amazon Chronos-Bolt, a pretrained open-source time-series foundation model.

    Zero-shot (no training on your data). Needs `pip install torch chronos-forecasting`
    and downloads weights from Hugging Face on first use.
    """
    name = "chronos"

    def __init__(self, model_id: str = "amazon/chronos-bolt-small", device: str = "cpu"):
        self.model_id, self.device, self._pipe = model_id, device, None

    def _load(self):
        import torch
        from chronos import BaseChronosPipeline

        self._pipe = BaseChronosPipeline.from_pretrained(
            self.model_id, device_map=self.device, torch_dtype=torch.float32
        )

    def predict_path(self, weekly, horizon):
        import torch

        if self._pipe is None:
            self._load()
        lp = np.log(weekly["price"].to_numpy(dtype="float32"))
        quantiles, _ = self._pipe.predict_quantiles(
            context=torch.tensor(lp), prediction_length=horizon, quantile_levels=[0.5]
        )
        return quantiles[0, :, 0].numpy().astype(float) - float(lp[-1])


def get_models(names: list[str]) -> list[Forecaster]:
    registry = {
        "naive": lambda: Naive(),
        "drift": lambda: Drift(),
        "ridge": lambda: DirectRegression("ridge", _ridge),
        "gbm": lambda: DirectRegression("gbm", _gbm),
        "ensemble": lambda: Ensemble([DirectRegression("ridge", _ridge), DirectRegression("gbm", _gbm)]),
        "chronos": lambda: Chronos(),
    }
    unknown = [n for n in names if n not in registry]
    if unknown:
        raise ValueError(f"Unknown model(s) {unknown}; choose from {sorted(registry)}")
    return [registry[n]() for n in names]
