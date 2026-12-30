"""Direct regression models and their ensemble."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..features import build_features
from .base import Forecaster

MIN_REGRESSION_CASES = 60


class DirectRegression(Forecaster):
    """One regressor per horizon on leak-free features, target = log(P[t+h]/P[t])."""

    def __init__(self, name: str, make_estimator):
        self.name = name
        self.make_estimator = make_estimator

    def predict_path(self, weekly, horizon):
        return self._predict_paths(weekly, horizon, [self.make_estimator])[:, 0]

    def _predict_paths(self, weekly, horizon, estimators, *, added=None, audit=None):
        feats = build_features(weekly)
        use_added = added is not None and added.iloc[-1].notna().all()
        inputs = feats.join(added.fillna(0.0)) if use_added else feats
        lp = np.log(weekly["price"])
        imp = weekly["imputed"].astype(float)
        x_last = inputs.iloc[[-1]].fillna(0.0)
        out = np.zeros((horizon, len(estimators)))
        for h in range(1, horizon + 1):
            y = lp.shift(-h) - lp
            ok = y.notna() & feats.notna().all(axis=1) & ((imp + imp.shift(-h)) == 0)
            n = int(ok.sum())
            if audit is not None:
                audit(h, ok, n, use_added)
            if n < MIN_REGRESSION_CASES:  # too little history -> random walk
                continue
            for column, make_estimator in enumerate(estimators):
                est = make_estimator()
                est.fit(inputs[ok], y[ok])
                out[h - 1, column] = float(est.predict(x_last)[0])
        return out


class FeatureGroupRegression(DirectRegression):
    """Add features on the parent's exact training cases and record fallback reasons."""

    def __init__(self, name, parent, build_group):
        super().__init__(name, parent.make_estimator)
        self.build_group = build_group
        self.diagnostics = {}

    def predict_path(self, weekly, horizon):
        added = self.build_group(weekly)
        if not added.index.equals(weekly.index) or added.shape[1] == 0:
            raise ValueError("Feature group must align with the supplied history")
        added = added.replace([np.inf, -np.inf], np.nan)
        has_group = added.notna().all(axis=1)
        origin = weekly.index[-1]

        def audit(h, ok, n, use_added):
            fallback = ""
            if n < MIN_REGRESSION_CASES:
                fallback = "insufficient_training"
            elif not use_added:
                fallback = "missing_feature"
            self.diagnostics[origin, h] = (n, int((ok & has_group).sum()), fallback)

        return self._predict_paths(
            weekly, horizon, [self.make_estimator], added=added, audit=audit
        )[:, 0]

    def case_diagnostics(self, cases):
        keys = pd.MultiIndex.from_tuples(self.diagnostics, names=["origin", "h"])
        audit = pd.DataFrame(
            list(self.diagnostics.values()),
            index=keys,
            columns=["training_n", "training_feature_n", "fallback"],
        )
        rows = cases.join(audit, on=["origin", "h"], validate="many_to_one")
        if rows["fallback"].isna().any():
            raise ValueError("Missing forecast diagnostics for feature group")
        return rows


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
