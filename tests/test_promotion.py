import pandas as pd
import pytest

from cardamom.analytics.forecast import select_forecast
from cardamom.eval.gate import promotion_gate
from cardamom.eval.intervals import split_calibrated_backtest, split_forecast_table
from cardamom.eval.metrics import metrics
from cardamom.models import Naive
from tests.helpers import synthetic_weekly


def test_gate_needs_positive_skill_and_calibrated_bands_in_both_windows():
    rows = []
    cases = {
        "passes_on_consistency": [(0.01, 0.9, 0.75), (0.01, 0.9, 0.85)],
        "fails_negative_skill": [(0.05, 0.01, 0.8), (-0.01, 0.8, 0.8)],
        "fails_coverage": [(0.01, 0.01, 0.851), (0.02, 0.8, 0.8)],
        "fails_missing_window": [(0.01, 0.01, 0.8)],
        "fails_missing_coverage": [(0.01, 0.01, 0.8), (0.02, 0.01, None)],
        "naive": [(0, None, 0.8), (0, None, 0.8)],
    }
    for name, entries in cases.items():
        for window, (skill, p, coverage) in zip(("recent_3y", "since_2020"), entries):
            rows.append(
                dict(
                    model=name,
                    h=1,
                    window=window,
                    skill_vs_naive=skill,
                    dm_pvalue=p,
                    coverage_80=coverage,
                )
            )
    rows.extend(
        dict(
            model="passes_on_consistency",
            h=2,
            window=w,
            skill_vs_naive=0,
            dm_pvalue=0.001,
            coverage_80=0.8,
        )
        for w in ("recent_3y", "since_2020")
    )
    gate = promotion_gate(pd.DataFrame(rows))
    assert gate.loc[gate.status.eq("PASS"), ["model", "h"]].values.tolist() == [
        ["passes_on_consistency", 1]
    ]


def test_split_intervals_use_only_calibration_and_score_held_out_coverage():
    weekly = synthetic_weekly(10)
    calibration = pd.DataFrame(
        {
            "target_week": weekly.index[1:5],
            "model": "naive",
            "h": 1,
            "pred_change": 0.0,
            "actual_change": [-0.13, -0.03, 0.07, 0.17],
        }
    )
    test = pd.DataFrame(
        {
            "origin": weekly.index[5:7],
            "target_week": weekly.index[6:8],
            "model": "naive",
            "h": 1,
            "last_logp": 7.0,
            "pred_change": 0.0,
            "actual_change": [0.10, 0.20],
        }
    )
    scored = split_calibrated_backtest(test, calibration)
    assert scored.iloc[0][["q10", "q50", "q90"]].tolist() == pytest.approx(
        [-0.10, 0.02, 0.14]
    )
    assert metrics(scored).iloc[0]["coverage_80"] == 0.5
    changed = split_calibrated_backtest(test.assign(actual_change=100), calibration)
    pd.testing.assert_frame_equal(
        changed[["q10", "q50", "q90"]], scored[["q10", "q50", "q90"]]
    )
    with pytest.raises(ValueError, match="precede"):
        split_calibrated_backtest(test, calibration.assign(target_week=weekly.index[5]))

    forecast = split_forecast_table(
        weekly,
        [Naive()],
        calibration,
    )
    first = forecast.iloc[0]
    assert first["calibration_n"] == 4 and first["p_up"] == 0.5
    assert first["price_q50"] / first["price_med"] == pytest.approx(1.0202013400267558)
    assert first["p_up_lo"] < 0.5 < first["p_up_hi"]


def test_headline_picks_best_passing_model_for_selected_horizon_or_naive():
    names = ["naive", "winner", "better_but_failed", "runner_up"]
    paths = pd.DataFrame([{"model": model, "h": h} for model in names for h in (1, 2)])
    table = pd.DataFrame(
        [
            dict(
                model=model,
                h=h,
                status="PASS"
                if model in {"winner", "runner_up"} and h == 2
                else "FAIL",
                skill_vs_naive_recent_3y=skill,
                skill_vs_naive_since_2020=skill,
            )
            for model, skill in zip(names, [0, 0.1, 0.9, 0.05], strict=True)
            for h in (1, 2)
        ]
    )
    assert select_forecast(paths, table, 1)[0] == "naive"
    model, path = select_forecast(paths, table, 2)
    assert model == "winner" and path["h"].tolist() == [1, 2]
    assert path.model.tolist() == ["naive", "winner"]
