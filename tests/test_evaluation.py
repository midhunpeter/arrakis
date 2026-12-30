import json
import math

import numpy as np
import pandas as pd
import pytest

from cardamom import config, pipeline
from cardamom.eval.backtest import rolling_backtest
from cardamom.eval.baselines import Momentum, SeasonalNaive
from cardamom.eval.intervals import QUANTILES, walk_forward_quantiles
from cardamom.eval.metrics import diebold_mariano, metrics
from cardamom.pipeline import run
from tests.helpers import synthetic_weekly


def test_diebold_mariano_matches_hand_computed_bartlett_hln_example():
    # Mean 3, lag-zero covariance 14/4, lag-one covariance -3/4.
    # For h=2 the lag-one Bartlett weight is 1/2 and the HLN factor is sqrt(6)/4.
    statistic, pvalue = diebold_mariano(np.array([1, 3, 2, 6]), horizon=2)
    expected = 3 * math.sqrt(6 / 11)
    u = expected / math.sqrt(3)
    # Closed-form two-sided Student-t tail with three degrees of freedom.
    tail = 1 - 2 / math.pi * (math.atan(u) + u / (1 + u**2))
    assert statistic == pytest.approx(expected)
    assert pvalue == pytest.approx(tail)
    assert np.isnan(diebold_mariano(np.ones(4), horizon=2)).all()
    assert np.isnan(diebold_mariano(np.arange(4), horizon=4)).all()


def _paired_forecasts(weekly: pd.DataFrame) -> pd.DataFrame:
    rows = []
    actuals = [2, -2, 1, -1]
    predictions = [1, -1, -1, -2]
    for index, (actual, prediction) in enumerate(
        zip(actuals, predictions, strict=True)
    ):
        for name, point in [("naive", 0), ("model", prediction)]:
            rows.append(
                {
                    "model": name,
                    "h": 1,
                    "origin": weekly.index[index],
                    "target_week": weekly.index[index + 1],
                    "pred_change": point,
                    "actual_change": actual,
                    "last_logp": 0.0,
                    "q10": [0, np.nan, np.nan, -3][index],
                    "q50": [1, np.nan, np.nan, -2][index],
                    "q90": [3, np.nan, np.nan, -1.5][index],
                }
            )
    return pd.DataFrame(rows)


def test_metrics_score_matched_naive_losses_quantiles_coverage_and_direction():
    weekly = synthetic_weekly(5)
    report = metrics(_paired_forecasts(weekly), weekly=weekly).set_index("model")
    model = report.loc["model"]

    assert model["mase"] == pytest.approx(5 / 6)
    assert model["skill_vs_naive"] == pytest.approx(1 / 6)
    assert model["dm_n"] == 4
    assert model["interval_n"] == 2
    assert model["coverage_80"] == pytest.approx(0.5)
    assert model[
        ["pinball_q10", "pinball_q50", "pinball_q90"]
    ].tolist() == pytest.approx([0.2, 0.5, 0.275])
    assert model["dir_acc"] == pytest.approx(0.75)
    assert model["base_up_rate"] == model["dir_baseline_rate"] == 0.5
    assert model["dir_n"] == 4
    assert model["dir_binom_pvalue"] == pytest.approx(0.625)
    assert report.loc["naive", "dir_n"] == 0
    assert pd.isna(report.loc["naive", "dir_binom_pvalue"])


def test_metrics_exclude_imputed_targets_even_if_supplied_to_the_scorer():
    weekly = synthetic_weekly(5, imputed_at=(4,))
    bt = _paired_forecasts(weekly)
    imputed_target = bt["target_week"].eq(weekly.index[-1])
    bt.loc[imputed_target, ["actual_change", "pred_change", *QUANTILES]] = 1000

    result = metrics(bt, weekly=weekly)
    expected = metrics(bt.loc[~imputed_target], weekly=weekly)

    pd.testing.assert_frame_equal(result, expected)
    assert result["n"].tolist() == [3, 3]
    assert result["dm_n"].tolist() == [3, 3]


def test_walk_forward_quantiles_ignore_residuals_until_the_target_is_observed():
    weekly = synthetic_weekly(6)
    bt = pd.DataFrame(
        {
            "origin": weekly.index[:4],
            "target_week": weekly.index[2:],
            "model": "model",
            "h": 2,
            "pred_change": 0.0,
            "actual_change": [1, 3, 1000, 5000],
        }
    )
    calibrated = walk_forward_quantiles(bt)
    assert calibrated.loc[:1, list(QUANTILES)].isna().all().all()
    assert calibrated.loc[2, list(QUANTILES)].tolist() == [1, 1, 1]
    assert calibrated.loc[3, list(QUANTILES)].tolist() == pytest.approx([1.2, 2, 2.8])

    bt.loc[2:, "actual_change"] = -1000
    pd.testing.assert_frame_equal(
        walk_forward_quantiles(bt)[list(QUANTILES)], calibrated[list(QUANTILES)]
    )


def test_new_baselines_return_seasonal_path_and_thirteen_week_momentum():
    weekly = synthetic_weekly(70, imputed_at=(19,))
    weekly["price"] = np.exp(np.arange(70) * 0.01)
    seasonal = SeasonalNaive().predict_path(weekly, 3)
    assert seasonal.tolist() == pytest.approx([-0.51, 0.0, -0.49])
    assert Momentum().predict_path(weekly, 3).tolist() == pytest.approx(
        [0.01, 0.02, 0.03]
    )
    weekly["price"] = weekly["price"].iloc[::-1].to_numpy()
    assert Momentum().predict_path(weekly, 3).tolist() == pytest.approx(
        [-0.01, -0.02, -0.03]
    )


@pytest.mark.parametrize(
    "baseline", [SeasonalNaive(), Momentum()], ids=lambda model: model.name
)
def test_new_baselines_do_not_use_prices_after_the_forecast_origin(baseline):
    weekly = synthetic_weekly(100)
    cut = weekly.index[80]
    changed = weekly.copy()
    changed.loc[changed.index > cut, "price"] *= 100
    before = rolling_backtest(weekly, [baseline], min_train=52, horizon=4)
    after = rolling_backtest(changed, [baseline], min_train=52, horizon=4)
    early = before["origin"].le(cut)
    assert early.any()
    pd.testing.assert_series_equal(
        before.loc[early, "pred_change"], after.loc[early, "pred_change"]
    )


def test_pipeline_reports_both_windows_and_appends_model_trials(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(config, "ARTIFACT_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")

    _, bt, report, _ = run(
        model_names=["momentum"], verbose=False, run_kind="scheduled_refresh"
    )
    windows = bt.groupby("window")["origin"].min()
    assert list(report["window"].unique()) == ["recent_3y", "since_2020"]
    assert windows.loc["since_2020"] >= pd.Timestamp("2020-01-01")
    assert windows.loc["since_2020"] < windows.loc["recent_3y"]
    assert set(report["model"]) == {"naive", "momentum"}
    assert (report["calibration_through"] < report["window"].map(windows)).all()
    assert report["interval_n"].eq(report["n"]).all()
    bundle = json.loads((config.ARTIFACT_DIR / "forecast_page.json").read_text())
    assert {row["model"] for row in bundle["comparison"]} == {"naive", "momentum"}

    monkeypatch.setattr(config, "LEGACY", True)
    _, _, legacy_report, _ = run(model_names=["naive"], step=8, verbose=False)
    assert "mase" not in legacy_report and "window" not in legacy_report
    trials = pd.read_csv(config.RESULTS_DIR / "trials.csv")
    assert trials["model"].tolist() == ["naive", "momentum", "naive"]
    assert trials["run_id"].nunique() == 2
    for trial in trials.itertuples():
        settings = json.loads(trial.config)
        path = config.RESULTS_DIR / "metrics" / f"{trial.run_id}.csv"
        assert set(pd.read_csv(path)["window"]) == set(settings["windows"])


@pytest.mark.parametrize("legacy", [False, True])
def test_cli_uses_the_requested_modes_default_models(monkeypatch, legacy):
    def capture_run(raw_path, model_names, *, step, legacy):
        names = [
            model.name for model in pipeline._evaluation_models(model_names, legacy)
        ]
        expected = (
            config.DEFAULT_MODELS
            if legacy
            else [*config.DEFAULT_MODELS, *config.EVALUATION_BASELINES]
        )
        assert names == expected
        assert step == config.BACKTEST_STEP

    monkeypatch.setattr(pipeline, "run", capture_run)
    monkeypatch.setattr(
        "sys.argv", ["cardamom.pipeline", *(["--legacy"] if legacy else [])]
    )
    pipeline.main()
