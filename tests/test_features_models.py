import numpy as np
import pandas as pd

from cardamom.backtest import metrics, rolling_backtest
from cardamom.features import build_features
from cardamom.models import Drift, Naive, get_models
from tests.helpers import synthetic_weekly


def test_features_use_only_past_data():
    w = synthetic_weekly(260)
    cut = 200
    w2 = w.copy()
    w2.iloc[cut + 1 :, w2.columns.get_loc("price")] *= 3  # change the future only
    w2.iloc[cut + 1 :, w2.columns.get_loc("qty_sold")] *= 5
    a, b = build_features(w), build_features(w2)
    pd.testing.assert_frame_equal(a.iloc[: cut + 1], b.iloc[: cut + 1])


def test_backtest_predictions_do_not_depend_on_future():
    w = synthetic_weekly(260)
    k = 215
    w2 = w.copy()
    w2.iloc[k + 1 :, w2.columns.get_loc("price")] *= 2
    kw = dict(
        models=get_models(["naive", "drift", "ridge"]),
        horizon=4,
        n_weeks=60,
        step=5,
        min_train=120,
    )
    a = rolling_backtest(w, **kw)
    b = rolling_backtest(w2, **kw)
    key = ["origin", "h", "model"]
    m = a.merge(b, on=key, suffixes=("_a", "_b"))
    early = m[m["origin"] <= w.index[k]]
    assert len(early) > 0
    assert np.allclose(early["pred_change_a"], early["pred_change_b"])


def test_backtest_skips_imputed_targets_and_scores_naive_as_zero_skill():
    w = synthetic_weekly(260, imputed_at=(230, 231))
    bt = rolling_backtest(
        w, get_models(["naive", "drift"]), horizon=4, n_weeks=60, step=5, min_train=120
    )
    assert not bt["target_week"].isin([w.index[230], w.index[231]]).any()
    m = metrics(bt)
    naive = m[m["model"] == "naive"]
    assert np.allclose(naive["skill_vs_naive"], 0.0)
    assert (m["n"] > 0).all()


def test_paths_have_right_length_and_naive_is_flat():
    w = synthetic_weekly(260)
    assert (
        np.all(Naive().predict_path(w, 7) == 0) and len(Drift().predict_path(w, 7)) == 7
    )
    assert len(get_models(["ensemble"])[0].predict_path(w, 3)) == 3
