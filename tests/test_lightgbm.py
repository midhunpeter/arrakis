import sys

import numpy as np
import pandas as pd
import pytest

from cardamom import config
from cardamom.data.clean import load_raw
from cardamom.eval.backtest import rolling_backtest
from cardamom.eval.lightgbm_bakeoff import (
    TUNING_CUTOFF,
    _tuning_scores,
    selection_history,
)
from cardamom.models import get_models
from cardamom.models.baselines import Naive
from cardamom.models.lightgbm import LightGBM, QuantileLightGBM
from tests.helpers import synthetic_weekly


@pytest.fixture
def backend():
    try:
        return pytest.importorskip("lightgbm")
    except OSError as error:
        pytest.skip(f"LightGBM native runtime unavailable: {error}")


def test_lightgbm_registry_reuses_history_and_returns_ordered_paths(backend):
    point, quantiles = get_models(["lgbm", "lgbm_quantile"])
    history = synthetic_weekly(155)
    path = point.predict_path(history, 3)
    bands = quantiles.predict_quantile_paths(history, 3)
    assert path.shape == (3,)
    assert bands.shape == (3, 3)
    assert np.isfinite(path).all() and np.isfinite(bands).all()
    assert np.any(path != 0) and np.any(bands != 0)
    assert (np.diff(bands, axis=1) >= 0).all()
    np.testing.assert_array_equal(path, point.predict_path(history, 3))
    np.testing.assert_array_equal(bands[:, 1], quantiles.predict_path(history, 3))
    np.testing.assert_array_equal(bands, quantiles.predict_quantile_paths(history, 3))


def test_lightgbm_models_are_independent_of_future_observations(backend):
    weekly = synthetic_weekly(175, imputed_at=(154, 164))
    cutoff = weekly.index[159]
    changed = weekly.copy()
    changed.loc[changed.index > cutoff, "price"] *= 3
    changed.loc[changed.index > cutoff, "qty_sold"] *= 2
    models = get_models(["lgbm", "lgbm_quantile"])
    fixed = dict(
        models=models, start_at=weekly.index[150], horizon=3, native_quantiles=True
    )
    original = rolling_backtest(weekly, **fixed)
    modified = rolling_backtest(changed, **fixed)
    columns = [
        "origin",
        "target_week",
        "model",
        "h",
        "pred_change",
        "q10",
        "q50",
        "q90",
    ]
    issued = original.loc[original.origin.le(cutoff)]
    assert issued["pred_change"].ne(0).any()
    assert issued.loc[issued.model.eq("lgbm_quantile"), "q50"].notna().all()
    assert (issued.target_week > cutoff).any()
    assert not original.origin.isin(weekly.index[weekly.imputed]).any()
    assert not original.target_week.isin(weekly.index[weekly.imputed]).any()
    pd.testing.assert_frame_equal(
        issued[columns], modified.loc[modified.origin.le(cutoff), columns]
    )


def test_crossing_is_rearranged_per_horizon(monkeypatch):
    model = QuantileLightGBM()

    class Estimator:
        def __init__(self, alpha):
            self.alpha = alpha

        def fit(self, features, labels):
            assert len(features) == len(labels)

        def predict(self, features):
            return [1 - self.alpha]

    monkeypatch.setattr(model, "_make_estimator", Estimator)
    history = synthetic_weekly(155)
    bands = model.predict_quantile_paths(history, 2)
    np.testing.assert_allclose(bands, [[0.1, 0.5, 0.9]] * 2)
    np.testing.assert_array_equal(bands[:, 1], model.predict_path(history, 2))


def test_missing_optional_dependency_is_reported_on_fit(monkeypatch):
    monkeypatch.setitem(sys.modules, "lightgbm", None)
    model = LightGBM()
    with pytest.raises(ModuleNotFoundError, match="model-bakeoff"):
        model.predict_path(synthetic_weekly(155), 1)


def test_tuning_uses_only_pre_cutoff_auctions_and_validation_targets():
    raw = load_raw(config.RAW_FILE)
    future = raw.date.ge(pd.Timestamp(TUNING_CUTOFF))
    changed = raw.copy()
    changed.loc[future, "price_avg"] *= 3
    pd.testing.assert_frame_equal(selection_history(raw), selection_history(changed))

    class RecordingNaive(Naive):
        def predict_path(self, weekly, horizon):
            origins.append(weekly.index[-1])
            return super().predict_path(weekly, horizon)

    origins = []
    weekly = synthetic_weekly(260, start="2015-10-11")
    assert weekly.index[-1] >= pd.Timestamp(TUNING_CUTOFF)
    scores = _tuning_scores(weekly, [RecordingNaive()])
    assert len(origins) > 1 and max(origins) < pd.Timestamp(TUNING_CUTOFF)
    last_week = weekly.index[weekly.index < TUNING_CUTOFF][-1]
    assert scores.loc[scores.h.eq(12), "n"].item() == sum(
        origin + pd.Timedelta(weeks=12) <= last_week for origin in origins
    )
