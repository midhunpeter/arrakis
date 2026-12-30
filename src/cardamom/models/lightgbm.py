"""Direct LightGBM models on the existing auction features."""

from functools import partial

import numpy as np

from .ml import DirectRegression

QUANTILE_LEVELS = (0.1, 0.5, 0.9)


class LightGBM(DirectRegression):
    def __init__(self, *, n_estimators=60, num_leaves=4, min_child_samples=30):
        self.settings = {
            "n_estimators": n_estimators,
            "num_leaves": num_leaves,
            "min_child_samples": min_child_samples,
            "learning_rate": 0.05,
            "n_jobs": 1,
            "random_state": 0,
            "verbosity": -1,
            "deterministic": True,
            "force_col_wise": True,
        }
        super().__init__("lgbm", self._make_estimator)

    def _make_estimator(self, alpha=None):
        try:
            from lightgbm import LGBMRegressor
        except ModuleNotFoundError as error:
            if error.name != "lightgbm":
                raise
            raise ModuleNotFoundError(
                "Install the model-bakeoff extra to use LightGBM."
            ) from error
        except OSError as error:
            raise RuntimeError(
                f"LightGBM could not load its native runtime: {error}"
            ) from error

        objective = (
            {"objective": "regression"}
            if alpha is None
            else {"objective": "quantile", "alpha": alpha}
        )
        return LGBMRegressor(**self.settings, **objective)

    @property
    def trial_parameters(self):
        return self.make_estimator().get_params()


class QuantileLightGBM(LightGBM):
    def __init__(self, **settings):
        super().__init__(**settings)
        self.name = "lgbm_quantile"
        self.make_estimator = partial(self._make_estimator, 0.5)

    @property
    def trial_parameters(self):
        return {
            "estimators": {
                str(q): self._make_estimator(q).get_params() for q in QUANTILE_LEVELS
            },
            "crossing": "sort quantiles within each horizon",
        }

    def predict_quantile_paths(self, weekly, horizon):
        estimators = [partial(self._make_estimator, q) for q in QUANTILE_LEVELS]
        return np.sort(self._predict_paths(weekly, horizon, estimators), axis=1)

    def predict_path(self, weekly, horizon):
        return self.predict_quantile_paths(weekly, horizon)[:, 1]
