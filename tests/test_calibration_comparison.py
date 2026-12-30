import json

import numpy as np
import pandas as pd
import pytest

from cardamom import config
from cardamom.data.clean import RENAME
from cardamom.eval import calibration_comparison as comparison
from cardamom.eval.backtest import rolling_backtest
from cardamom.eval.intervals import QUANTILES, split_calibrated_backtest
from cardamom.models.baselines import Naive
from tests.helpers import auction_rows, synthetic_weekly


def _points(weekly):
    grid = {"models": [Naive()], "horizon": 2, "min_train": 15, "step": 1}
    cutoff = weekly.index[60]
    test = rolling_backtest(weekly, start_at=cutoff, **grid)
    calibration = rolling_backtest(weekly.loc[weekly.index < cutoff], **grid)
    return test, calibration


def test_calibration_target_equal_to_first_origin_is_rejected():
    weekly = synthetic_weekly(85)
    test, calibration = _points(weekly)
    calibration.loc[calibration.index[-1], "target_week"] = test["origin"].min()
    with pytest.raises(ValueError, match="must precede every test origin"):
        comparison.compare_bands(test, calibration, comparison.trailing_scale(weekly))


def test_future_volatility_mutation_preserves_earlier_scales_and_bands():
    weekly = synthetic_weekly(85)
    cutoff = weekly.index[70]
    changed = weekly.copy()
    changed.loc[weekly.index > cutoff, "price"] *= 2
    test, calibration = _points(weekly)
    changed_test, changed_calibration = _points(changed)
    scale, changed_scale = map(comparison.trailing_scale, (weekly, changed))
    _, original, _ = comparison.compare_bands(test, calibration, scale)
    _, mutated, _ = comparison.compare_bands(
        changed_test, changed_calibration, changed_scale
    )
    pd.testing.assert_series_equal(scale.loc[:cutoff], changed_scale.loc[:cutoff])
    early = test["origin"].le(cutoff)
    pd.testing.assert_frame_equal(
        original.loc[early, list(QUANTILES)], mutated.loc[early, list(QUANTILES)]
    )
    assert original.loc[early, "fallback"].eq("").all()
    assert not original.loc[~early, "q90"].equals(mutated.loc[~early, "q90"])


@pytest.mark.parametrize("remove_week", [False, True])
def test_scale_excludes_both_returns_touching_an_unobserved_week(remove_week):
    weekly = synthetic_weekly(14, imputed_at=(7,))
    if remove_week:
        weekly = weekly.drop(weekly.index[7])
    complete = synthetic_weekly(14)
    expected = np.log(complete["price"]).diff().iloc[1:].drop(complete.index[[7, 8]])
    assert comparison.trailing_scale(weekly).iloc[-1] == pytest.approx(expected.std())
    weekly.loc[weekly.index[3], "imputed"] = True
    assert pd.isna(comparison.trailing_scale(weekly).iloc[-1])


def test_missing_issuance_history_and_low_calibration_counts_use_split():
    weekly = synthetic_weekly(85, imputed_at=(53, 56))
    test, calibration = _points(weekly)
    scale = comparison.trailing_scale(weekly)
    original, scaled, counts = comparison.compare_bands(test, calibration, scale)
    first = test["origin"].eq(weekly.index[60])
    assert scaled.loc[first, "fallback"].eq("missing_scale").all()
    pd.testing.assert_frame_equal(
        original.loc[first, list(QUANTILES)], scaled.loc[first, list(QUANTILES)]
    )
    assert counts["calibration_missing_scale_n"].gt(0).all()

    small = calibration.loc[calibration["origin"].lt(weekly.index[24])]
    original, scaled, counts = comparison.compare_bands(test, small, scale)
    assert counts["scaled_calibration_n"].eq(comparison.MIN_RESIDUALS - 1).all()
    assert (
        scaled.loc[~first & test["origin"].map(scale).notna(), "fallback"]
        .eq("insufficient_calibration")
        .all()
    )
    pd.testing.assert_frame_equal(original[list(QUANTILES)], scaled[list(QUANTILES)])


def test_flat_series_uses_reference_for_all_issuances():
    weekly = synthetic_weekly(85).assign(price=1000.0)
    test, calibration = _points(weekly)
    original, scaled, counts = comparison.compare_bands(
        test, calibration, comparison.trailing_scale(weekly)
    )
    assert scaled["fallback"].eq("zero_scale").all()
    assert counts["scaled_calibration_n"].eq(0).all()
    assert counts["calibration_zero_scale_n"].eq(counts["split_calibration_n"]).all()
    pd.testing.assert_frame_equal(original[list(test)], scaled[list(test)])
    assert scaled[list(QUANTILES)].eq(0).all().all()


def test_residual_quantiles_fit_by_horizon_and_points_are_identical():
    weekly = synthetic_weekly(85)
    scale = comparison.trailing_scale(weekly)
    test, calibration = _points(weekly)
    original, scaled, _ = comparison.compare_bands(test, calibration, scale)
    pd.testing.assert_frame_equal(
        original.drop(columns="fallback"), split_calibrated_backtest(test, calibration)
    )
    pd.testing.assert_frame_equal(original[list(test)], scaled[list(test)])
    for horizon, cases in scaled.groupby("h"):
        errors = calibration.loc[calibration["h"].eq(horizon)]
        offsets = np.quantile(
            errors["actual_change"] / errors["origin"].map(scale),
            list(QUANTILES.values()),
        )
        np.testing.assert_allclose(
            cases[list(QUANTILES)], np.outer(cases["origin"].map(scale), offsets)
        )


def test_comparison_freezes_both_methods_before_scoring_and_logs_once(
    tmp_path, monkeypatch
):
    raw_path = tmp_path / "auctions.csv"
    weekly = synthetic_weekly(540)
    rows = [
        (week, "Test auctions", 10, 1000, 900, price * 1.2, price * 0.8, price)
        for week, price in weekly["price"].items()
    ]
    auction_rows(rows).rename(
        columns={value: key for key, value in RENAME.items()}
    ).to_csv(raw_path, index=False)
    monkeypatch.setattr(config, "RAW_FILE", raw_path)
    results_dir = tmp_path / "results"
    score = comparison._score

    def check_plan(weekly, models, plan):
        for method, run_id in plan["comparison_runs"].items():
            path = results_dir / "runs" / run_id / "manifest.json"
            manifest = json.loads(path.read_text())
            assert manifest["status"] == "planned"
            assert manifest["plan"]["method"] == method
        return score(weekly, models, plan)

    monkeypatch.setattr(comparison, "_score", check_plan)
    comparison.run(results_dir)
    trials = pd.read_csv(results_dir / "trials.csv")
    summary = pd.read_csv(results_dir / "calibration_comparison.csv")
    assert trials["model"].tolist() == ["naive", "naive"]
    assert len(summary) == 48 and summary["run_id"].nunique() == 2
    assert summary["n"].eq(summary["interval_n"]).all()
    assert summary["calibration_through"].lt(summary["first_test_origin"]).all()
    for run_id in trials["run_id"]:
        assert len(pd.read_csv(results_dir / "metrics" / f"{run_id}.csv")) == 24
