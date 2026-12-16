import numpy as np
import pandas as pd
import pytest

from cardamom.eval.backtest import rolling_backtest
from cardamom.models import get_models
from cardamom.models.statistical import StatisticalForecaster
from tests.helpers import synthetic_weekly


@pytest.mark.parametrize("name", ["ets", "arima", "theta"])
def test_statistical_forecasts_are_finite_and_independent_of_future_prices(name):
    pytest.importorskip("statsforecast")
    (model,) = get_models([name])
    assert model.trial_parameters["season_length"] == 1
    weekly = synthetic_weekly(175)
    cutoff = weekly.index[164]
    changed = weekly.copy()
    changed.loc[changed.index > cutoff, "price"] *= 10
    settings = {"models": [model], "horizon": 4, "n_weeks": 24, "step": 4}
    original = rolling_backtest(weekly, **settings)
    altered = rolling_backtest(changed, **settings)

    early = original["origin"].le(cutoff)
    assert early.any()
    assert np.isfinite(original["pred_change"]).all()
    pd.testing.assert_series_equal(
        original.loc[early, "pred_change"], altered.loc[early, "pred_change"]
    )


def test_short_history_uses_nonseasonal_log_prices_and_returns_log_changes(monkeypatch):
    stats_models = pytest.importorskip("statsforecast.models")
    weekly = synthetic_weekly(80)
    log_price = np.log(weekly["price"].to_numpy())

    class StubTheta:
        def __init__(self, season_length, decomposition_type):
            assert season_length == 1
            assert decomposition_type == "additive"

        def fit(self, values):
            np.testing.assert_allclose(values, log_price)
            return self

        def predict(self, h):
            assert h == 4
            return {"mean": log_price[-1] + np.arange(h) / 100}

    monkeypatch.setattr(stats_models, "Theta", StubTheta)
    path = StatisticalForecaster("theta").predict_path(weekly, horizon=4)
    np.testing.assert_allclose(path, np.arange(4) / 100)
