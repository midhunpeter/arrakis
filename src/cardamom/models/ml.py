"""Direct regression models and their ensemble."""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..features import build_features
from .base import Forecaster


class DirectRegression(Forecaster):
    """One regressor per horizon on leak-free features, target = log(P[t+h]/P[t])."""

    def __init__(self, name: str, make_estimator):
        self.name = name
        self.make_estimator = make_estimator

    def predict_path(self, weekly, horizon):
        return self._predict_paths(weekly, horizon, [self.make_estimator])[:, 0]

    def _predict_paths(self, weekly, horizon, estimators):
        feats = build_features(weekly)
        lp = np.log(weekly["price"])
        imp = weekly["imputed"].astype(float)
        x_last = feats.iloc[[-1]].fillna(0.0)
        out = np.zeros((horizon, len(estimators)))
        for h in range(1, horizon + 1):
            y = lp.shift(-h) - lp
            ok = y.notna() & feats.notna().all(axis=1) & ((imp + imp.shift(-h)) == 0)
            if ok.sum() < 60:  # too little history -> fall back to random walk
                continue
            for column, make_estimator in enumerate(estimators):
                est = make_estimator()
                est.fit(feats[ok], y[ok])
                out[h - 1, column] = float(est.predict(x_last)[0])
        return out


def _ridge():
    return make_pipeline(StandardScaler(), Ridge(alpha=30.0))


def _gbm():
    return HistGradientBoostingRegressor(
        loss="squared_error",
        max_depth=3,
        learning_rate=0.05,
        max_iter=120,
        min_samples_leaf=25,
        l2_regularization=1.0,
        random_state=0,
    )


class Ensemble(Forecaster):
    """Simple average of component forecasts (usually more stable than any one model)."""

    def __init__(self, members: list[Forecaster], name: str = "ensemble"):
        self.members, self.name = members, name

    def predict_path(self, weekly, horizon):
        return np.mean([m.predict_path(weekly, horizon) for m in self.members], axis=0)
