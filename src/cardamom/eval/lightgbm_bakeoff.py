"""Tune LightGBM before both report windows and archive the paired evaluation."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from .. import config
from ..data import clean_auctions, weekly_series
from ..data.clean import load_raw
from ..models import get_models
from ..models.baselines import Naive
from ..models.lightgbm import LightGBM, QuantileLightGBM
from .backtest import backtest_start, rolling_backtest
from .gate import promotion_gate
from .intervals import QUANTILES, split_calibrated_backtest
from .manifest import atomic_json, comparison_plan, input_hashes
from .metrics import metrics
from .results import run_directory, run_lock, save_manifest, write_results

TUNING_START = "2019-01-01"
# Earlier than the requested 2023 limit to protect since_2020 as well.
TUNING_CUTOFF = "2020-01-01"
CANDIDATES = (
    {"n_estimators": 60, "num_leaves": 4, "min_child_samples": 30},
    {"n_estimators": 100, "num_leaves": 8, "min_child_samples": 20},
)
MODEL_NAMES = ("lgbm", "lgbm_quantile")
PINBALL = [f"pinball_{q}" for q in QUANTILES]
SELECTION_FILE = "lightgbm_selection.json"


def selection_history(raw):
    before = raw.loc[raw["date"] < pd.Timestamp(TUNING_CUTOFF)]
    return weekly_series(clean_auctions(before)).loc[lambda w: w.index < TUNING_CUTOFF]


def _tuning_scores(weekly, models):
    history = weekly.loc[weekly.index < TUNING_CUTOFF]
    cases = rolling_backtest(
        history, models, start_at=TUNING_START, native_quantiles=True
    )
    if cases.empty or cases.target_week.max() >= pd.Timestamp(TUNING_CUTOFF):
        raise ValueError("Tuning requires nonempty validation targets before 2020")
    report = metrics(cases, weekly=history).assign(window="selection_2019")
    for model in models:
        rows = report[report.model.eq(model.name)]
        if set(rows.h) != set(range(1, config.HORIZON + 1)):
            raise ValueError(f"Incomplete selection horizons for {model.name}")
    return report


def _evaluation_scores(weekly, models):
    reports, official = [], []
    for window, settings in config.BACKTEST_WINDOWS.items():
        test = rolling_backtest(weekly, models, native_quantiles=True, **settings)
        calibration_history = weekly.iloc[: backtest_start(weekly, **settings)]
        calibration = rolling_backtest(calibration_history, models)
        split = split_calibrated_backtest(
            test.drop(columns=list(QUANTILES)), calibration
        )
        counts = calibration.groupby(["model", "h"]).size().rename("calibration_n")
        report = (
            metrics(split, weekly=weekly)
            .join(counts, on=["model", "h"])
            .assign(
                window=window,
                interval_method="frozen_split_residual",
                calibration_through=calibration.target_week.max(),
            )
        )
        native = (
            metrics(test, weekly=weekly)
            .query("model == 'lgbm_quantile'")
            .assign(
                window=window,
                interval_method="native_lightgbm",
            )
        )
        for rows, model_names in [
            (report, {m.name for m in models}),
            (native, {"lgbm_quantile"}),
        ]:
            keys = {
                (name, h) for name in model_names for h in range(1, config.HORIZON + 1)
            }
            if (
                set(zip(rows.model, rows.h, strict=True)) != keys
                or not (rows.n.eq(rows.dm_n) & rows.n.eq(rows.interval_n)).all()
                or not np.isfinite(rows[PINBALL + ["coverage_80"]]).all().all()
            ):
                raise ValueError(f"Incomplete paired evaluation in {window}")
        reports.extend([report, native])
        official.append(report)
    statuses = promotion_gate(pd.concat(official, ignore_index=True))[
        ["model", "h", "status"]
    ]
    result = pd.concat(reports, ignore_index=True).merge(
        statuses, on=["model", "h"], how="left", validate="many_to_one"
    )
    result.loc[result.interval_method.eq("native_lightgbm"), "status"] = pd.NA
    return result


def _record_run(results, models, plan, score):
    run_id = uuid4().hex
    directory = run_directory(results, run_id)
    now = datetime.now(timezone.utc).isoformat()
    manifest = {
        "version": 1,
        "run_id": run_id,
        "kind": "new_candidate",
        "phase": plan["phase"],
        "as_of": now,
        "plan": plan,
    }
    with run_lock(directory):
        save_manifest(directory, manifest, "planned")
        try:
            report = score()
            if input_hashes(config.RAW_FILE, models) != plan["inputs"]:
                raise ValueError("Auction inputs changed during evaluation")
            write_results(
                results,
                report,
                plan["expected_roster"],
                plan,
                now,
                manifest=manifest,
                model_parameters=plan["model_parameters"],
            )
            save_manifest(directory, manifest, "complete")
        except Exception as error:
            save_manifest(
                directory, manifest, "failed", error=f"{type(error).__name__}: {error}"
            )
            raise
    print(f"{plan['phase']}: {run_id}", flush=True)
    return run_id, report


def tune(results, raw):
    weekly = selection_history(raw)
    selected = {}
    all_trials = []
    for settings in CANDIDATES:
        models = [Naive(), LightGBM(**settings), QuantileLightGBM(**settings)]
        plan = comparison_plan(
            config.RAW_FILE,
            models,
            [m.name for m in models],
            config.BACKTEST_STEP,
            False,
        )
        plan.update(
            phase="lightgbm_selection",
            windows={"selection_2019": {"start_at": TUNING_START}},
            target_before=TUNING_CUTOFF,
            data_through=str(weekly.index[-1].date()),
            fold_design="expanding, four-week origin spacing",
            calibration="none; selection uses point errors and native quantiles",
            criteria={
                "lgbm": "mean horizon log MAE",
                "lgbm_quantile": "mean pinball across horizons and quantiles",
            },
            candidate_grid=list(CANDIDATES),
            candidate_budget=2 * len(CANDIDATES),
            tie_break="first configuration in grid",
        )
        run_id, report = _record_run(
            results, models, plan, lambda: _tuning_scores(weekly, models)
        )
        scores = {
            "lgbm": float(report.loc[report.model.eq("lgbm"), "mae_log"].mean()),
            "lgbm_quantile": float(
                report.loc[report.model.eq("lgbm_quantile"), PINBALL].to_numpy().mean()
            ),
        }
        if not np.isfinite(list(scores.values())).all():
            raise ValueError("Incomplete tuning objectives")
        all_trials.append({"run_id": run_id, "settings": settings, "scores": scores})
        for name, value in scores.items():
            if name not in selected or value < selected[name]["score"]:
                selected[name] = {
                    "run_id": run_id,
                    "settings": settings,
                    "score": value,
                }
    atomic_json(
        results / SELECTION_FILE,
        {
            "start": TUNING_START,
            "target_before": TUNING_CUTOFF,
            "inputs": plan["inputs"],
            "trials": all_trials,
            "selected": selected,
        },
    )
    return selected


def evaluate(results, raw):
    selection = json.loads((results / SELECTION_FILE).read_text())
    models = get_models(["naive", *MODEL_NAMES])
    for model in models[1:]:
        settings = selection["selected"][model.name]["settings"]
        if any(model.settings[name] != value for name, value in settings.items()):
            raise ValueError(
                f"Freeze the selected settings in the registry for {model.name}"
            )
    plan = comparison_plan(
        config.RAW_FILE, models, [m.name for m in models], config.BACKTEST_STEP, False
    )
    if selection["inputs"] != plan["inputs"]:
        raise ValueError("Auction inputs differ from the tuning inputs")
    weekly = weekly_series(clean_auctions(raw))
    plan.update(
        phase="lightgbm_report",
        data_through=str(weekly.index[-1].date()),
        original_selection=selection["selected"],
        quantile_diagnostics="native_lightgbm separate from the frozen split band",
    )
    return _record_run(
        results, models, plan, lambda: _evaluation_scores(weekly, models)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["tune", "evaluate"])
    parser.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR)
    args = parser.parse_args()
    # Exact same immutable seed and incremental inputs as the production pipeline.
    raw = load_raw(config.RAW_FILE)
    if args.stage == "tune":
        print(tune(args.results_dir, raw))
    else:
        evaluate(args.results_dir, raw)


if __name__ == "__main__":
    main()
