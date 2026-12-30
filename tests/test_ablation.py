import numpy as np
import pandas as pd
import pytest

from cardamom import config, pipeline
from cardamom.eval.ablation import (
    append_ablation,
    compare_group,
    group_summary,
    match_cases,
)
from cardamom.eval.backtest import rolling_backtest
from cardamom.eval.gate import promotion_gate
from cardamom.eval.metrics import metrics
from cardamom.features.arrivals import ARRIVALS_FEATURE, arrivals_features
from cardamom.models import get_models
from cardamom.models.ml import FeatureGroupRegression
from tests.helpers import synthetic_weekly


def test_arrivals_excludes_gaps_and_invalid_values_on_calendar_windows():
    weekly = synthetic_weekly(26, imputed_at=(22,)).assign(qty_arrived=10.0)
    weekly.loc[weekly.index[-4:], "qty_arrived"] = [1000.0, 20.0, np.inf, 0.0]
    assert np.isnan(arrivals_features(weekly).iloc[-1, 0])
    weekly.loc[weekly.index[-1], "qty_arrived"] = 40.0
    feature = arrivals_features(weekly)
    assert np.isnan(feature.iloc[-4, 0])
    assert feature.iloc[-1, 0] == pytest.approx(np.log(30 / ((22 * 10 + 20 + 40) / 24)))
    pd.testing.assert_series_equal(
        feature.iloc[-1], arrivals_features(weekly.drop(weekly.index[-4])).iloc[-1]
    )

    weekly["imputed"] = False
    weekly["qty_arrived"] = [np.nan] * 13 + [10.0] * 13
    assert arrivals_features(weekly).iloc[-1, 0] == 0.0
    weekly.loc[weekly.index[13], "qty_arrived"] = -1.0
    assert np.isnan(arrivals_features(weekly).iloc[-1, 0])


@pytest.mark.parametrize(
    "changed_column", ["qty_arrived", "price", "qty_sold", "imputed"]
)
def test_arrivals_feature_and_ridge_path_ignore_future_mutation(changed_column):
    weekly = synthetic_weekly(205, imputed_at=(180, 181))
    origin = weekly.index[183]
    changed = weekly.copy()
    future = changed.index > origin
    if changed_column == "imputed":
        changed.loc[changed.index[future][::2], changed_column] = True
    else:
        changed.loc[future, changed_column] *= 5
    history = weekly.loc[:origin]
    pd.testing.assert_frame_equal(
        arrivals_features(history), arrivals_features(changed).loc[:origin]
    )

    parent = get_models(["ridge"])[0]
    challenger = FeatureGroupRegression("ridge_arrivals", parent, arrivals_features)
    expected = challenger.predict_path(history, 4)
    for series in (weekly, changed):
        backtest = rolling_backtest(series, [challenger], start_at=origin, horizon=4)
        at_origin = backtest.loc[backtest.origin.eq(origin)]
        assert not at_origin.empty
        np.testing.assert_array_equal(at_origin.pred_change, expected[at_origin.h - 1])


def test_group_reaches_real_ridge_and_uses_identical_training_cases(monkeypatch):
    weekly = synthetic_weekly(180, imputed_at=(100, 101, 102))
    weekly.loc[weekly.index[70:76], "qty_arrived"] = np.nan
    parent = get_models(["ridge"])[0]
    original = parent.make_estimator
    fitted = []

    def spy():
        est = original()
        fit = est.fit

        def record(x, y):
            fitted.append((x.copy(), y.copy(), est))
            return fit(x, y)

        monkeypatch.setattr(est, "fit", record)
        return est

    parent.make_estimator = spy
    challenger = FeatureGroupRegression("ridge_arrivals", parent, arrivals_features)
    reference = parent.predict_path(weekly, 1)
    augmented = challenger.predict_path(weekly, 1)
    (old, y_old, _), (new, y_new, estimator) = fitted
    pd.testing.assert_frame_equal(old, new.drop(columns=ARRIVALS_FEATURE))
    pd.testing.assert_series_equal(y_old, y_new)
    group = arrivals_features(weekly)[ARRIVALS_FEATURE].reindex(old.index)
    assert group.isna().any() and group.notna().any()
    pd.testing.assert_series_equal(new[ARRIVALS_FEATURE], group.fillna(0.0))
    assert estimator.feature_names_in_[-1] == ARRIVALS_FEATURE
    assert estimator[-1].alpha == 30
    assert not np.array_equal(reference, augmented)
    assert challenger.diagnostics[weekly.index[-1], 1] == (
        len(old),
        int(group.count()),
        "",
    )


def test_missing_feature_and_short_history_fallbacks_are_flagged():
    weekly = synthetic_weekly(180).assign(qty_arrived=0.0)
    parent = get_models(["ridge"])[0]
    challenger = FeatureGroupRegression("ridge_arrivals", parent, arrivals_features)
    np.testing.assert_array_equal(
        challenger.predict_path(weekly, 4), parent.predict_path(weekly, 4)
    )
    short = weekly.iloc[:80]
    np.testing.assert_array_equal(challenger.predict_path(short, 4), np.zeros(4))
    cases = pd.DataFrame({"origin": [weekly.index[-1], short.index[-1]], "h": [1, 4]})
    assert challenger.case_diagnostics(cases).fallback.tolist() == [
        "missing_feature",
        "insufficient_training",
    ]


def paired_fixture():
    roster = ["naive", "ridge", "ridge_arrivals"]
    windows = {"recent_3y": {}, "since_2020": {}}
    plan = {
        "expected_roster": roster,
        "windows": windows,
        "horizon": 4,
        "research_focus_weeks": 4,
    }
    rows = []
    for window in windows:
        for origin in pd.date_range("2024-01-07", periods=6, freq="4W-SUN"):
            for model, prediction in zip(roster, [0.0, 3.0, 2.5], strict=True):
                rows.append(
                    {
                        "window": window,
                        "origin": origin,
                        "target_week": origin + pd.Timedelta(weeks=4),
                        "h": 4,
                        "model": model,
                        "actual_change": 1.0,
                        "last_logp": 8.0,
                        "pred_change": prediction,
                        "q10": 0.5,
                        "q50": 1.0,
                        "q90": 2.0,
                    }
                )
    return pd.DataFrame(rows), plan


def score(cases):
    return pd.concat(
        [metrics(rows).assign(window=w) for w, rows in cases.groupby("window")]
    )


def test_positive_paired_delta_can_still_fail_naive_gate_and_is_research_only():
    cases, plan = paired_fixture()
    full = score(cases)
    paired = score(match_cases(cases, plan["expected_roster"]))
    report = group_summary(full, paired, promotion_gate(full), plan).query("h == 4")
    assert report.paired_n.tolist() == [6, 6]
    assert report.skill_vs_naive.tolist() == [-0.5, -0.5]
    assert report.delta_vs_parent.tolist() == [0.5, 0.5]
    assert report.decision.eq("keep_for_research").all()
    assert report.gate.eq("FAIL").all()
    weaker = paired.model.eq("ridge_arrivals") & paired.window.eq("recent_3y")
    paired.loc[weaker, "skill_vs_naive"] = -1.0
    assert (
        group_summary(full, paired, promotion_gate(full), plan)
        .decision.eq("drop")
        .all()
    )


def test_restricted_cases_recompute_delta_and_block_gate_and_actual_mismatch():
    cases, plan = paired_fixture()
    first = cases.origin.eq(cases.origin.min())
    cases.loc[first, "actual_change"] = 2.0
    incomplete = cases.loc[~(first & cases.model.eq("ridge_arrivals"))]
    roster = plan["expected_roster"]
    full = score(incomplete)
    paired = score(match_cases(incomplete, roster))
    report = group_summary(
        full, paired, None, plan, "Incomplete comparison keys"
    ).query("h == 4")
    assert report.paired_n.tolist() == [5, 5]
    assert report.delta_vs_parent.tolist() == [0.5, 0.5]
    assert report.naive_full_n.tolist() == [6, 6]
    assert report.parent_excluded_n.tolist() == [1, 1]
    assert report.challenger_excluded_n.tolist() == [0, 0]
    assert report.decision.eq("defer").all()
    assert report.gate.eq("INELIGIBLE").all()
    mismatched = cases.copy()
    mismatched.loc[mismatched.index[0], "actual_change"] += 0.1
    with pytest.raises(ValueError, match="disagree on actuals"):
        match_cases(mismatched, roster)


def test_append_preserves_earlier_groups_and_rejects_same_key(tmp_path):
    first = pd.DataFrame(
        {"run_id": ["first"], "group": ["arrivals"], "window": ["recent_3y"], "h": [4]}
    )
    append_ablation(tmp_path, first)
    path = tmp_path / "ablation.csv"
    previous = path.read_bytes()
    append_ablation(tmp_path, first.assign(run_id="second", group="other"))
    assert path.read_bytes().startswith(previous)
    assert pd.read_csv(path).group.tolist() == ["arrivals", "other"]
    with pytest.raises(ValueError, match="already contains these keys"):
        append_ablation(tmp_path, first)


def test_comparison_rejects_grid_missing_the_same_case_in_all_arms(monkeypatch):
    weekly = synthetic_weekly(240)
    windows = {
        "recent_3y": {"start_at": weekly.index[210]},
        "since_2020": {"start_at": weekly.index[190]},
    }
    for start in (190, 210):
        weekly.loc[weekly.index[start - 3 : start + 1], "qty_arrived"] = 0.0
    monkeypatch.setattr(config, "BACKTEST_WINDOWS", windows)
    naive, parent = get_models(["naive", "ridge"])
    challenger = FeatureGroupRegression("ridge_arrivals", parent, arrivals_features)
    models = [naive, parent, challenger]
    plan = {
        "expected_roster": [model.name for model in models],
        "windows": windows,
        "step": config.BACKTEST_STEP,
        "horizon": config.HORIZON,
        "legacy": False,
        "research_focus_weeks": 4,
    }
    evaluate = pipeline._evaluate

    def omit_case(*args):
        backtests, _, calibrations = evaluate(*args)
        recent = backtests["recent_3y"]
        backtests["recent_3y"] = recent.loc[
            ~(recent.origin.eq(weekly.index[210]) & recent.h.eq(4))
        ]
        return (
            backtests,
            [score(frame.assign(window=w)) for w, frame in backtests.items()],
            calibrations,
        )

    monkeypatch.setattr(pipeline, "_evaluate", omit_case)
    report, full, fallbacks = compare_group(weekly, models, plan)
    assert report.challenger_full_n.eq(report.paired_n).all()
    assert report.decision.eq("defer").all()
    assert report.gate.eq("INELIGIBLE").all() and full.status.eq("INELIGIBLE").all()
    assert not fallbacks.empty and fallbacks.fallback.eq("missing_feature").all()
    assert report.test_fallback_n.sum() == fallbacks.phase.eq("test").sum()
