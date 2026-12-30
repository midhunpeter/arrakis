"""Compare two frozen naive bands offline without publishing forecasts."""

import argparse
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np
import pandas as pd

from .. import config
from ..data import clean_auctions, weekly_series
from ..data.clean import load_raw
from ..data.schema import CLEAN_AUCTIONS, RAW_AUCTIONS, WEEKLY_SERIES
from ..models.baselines import Naive
from .backtest import backtest_start, rolling_backtest
from .intervals import QUANTILES, residual_quantiles, split_calibrated_backtest
from .manifest import comparison_plan, digest, input_hashes
from .metrics import metrics
from .results import run_directory, save_manifest, write_results

SPLIT = "original_split"
SCALED = "volatility_scaled"
RETURN_WEEKS = 13
MIN_RETURNS = 10
MIN_RESIDUALS = 10
FALLBACKS = ("missing_scale", "zero_scale", "insufficient_calibration")
KEYS = ["model", "h"]


def trailing_scale(weekly: pd.DataFrame) -> pd.Series:
    """Sample volatility on adjacent observed returns through each Sunday."""
    price = weekly["price"]
    observed = weekly["imputed"].eq(False) & np.isfinite(price) & price.gt(0)
    adjacent = weekly.index.to_series().diff().eq(pd.Timedelta(weeks=1))
    returns = np.log(price.where(observed)).diff().where(adjacent)
    return returns.rolling(f"{RETURN_WEEKS * 7}D", min_periods=MIN_RETURNS).std(ddof=1)


def compare_bands(test, calibration, scale):
    # The reference implementation also enforces the strict calibration cutoff.
    original = split_calibrated_backtest(test, calibration)
    calibration_scale = calibration["origin"].map(scale)
    residual = calibration["actual_change"] - calibration["pred_change"]
    usable = np.isfinite(calibration_scale) & calibration_scale.gt(0)
    standardized = (residual / calibration_scale.where(usable)).replace(
        [np.inf, -np.inf], np.nan
    )
    scaled_calibration = calibration.loc[standardized.notna(), KEYS].assign(
        actual_change=standardized.dropna(), pred_change=0.0
    )
    counts = (
        calibration[KEYS]
        .assign(
            split_calibration_n=1,
            scaled_calibration_n=standardized.notna(),
            calibration_missing_scale_n=~np.isfinite(calibration_scale),
            calibration_zero_scale_n=calibration_scale.eq(0),
            calibration_other_excluded_n=usable & standardized.isna(),
        )
        .groupby(KEYS)
        .sum()
    )
    offsets = residual_quantiles(scaled_calibration).rename(
        columns={"q_lo": "q10", "q_hi": "q90"}
    )
    issued = original[KEYS].join(counts["scaled_calibration_n"], on=KEYS)
    issued = issued.join(offsets.set_index(KEYS), on=KEYS)
    issuance_scale = original["origin"].map(scale)
    fallback = np.select(
        [
            ~np.isfinite(issuance_scale),
            issuance_scale.eq(0),
            issued["scaled_calibration_n"].fillna(0).lt(MIN_RESIDUALS),
        ],
        FALLBACKS,
        default="",
    )
    scaled = original.assign(fallback=fallback)
    use_scaled = scaled["fallback"].eq("")
    quantiles = list(QUANTILES)
    scaled.loc[use_scaled, quantiles] = (
        issued[quantiles]
        .mul(issuance_scale, axis=0)
        .add(original["pred_change"], axis=0)
        .loc[use_scaled]
    )
    return original.assign(fallback=""), scaled, counts


def _score(weekly, models, plan):
    scale = trailing_scale(weekly)
    reports = []
    grid = {
        "step": plan["step"],
        "horizon": plan["horizon"],
        "min_train": plan["min_train_weeks"],
    }
    for window, settings in plan["windows"].items():
        test = rolling_backtest(weekly, models, **grid, **settings)
        cutoff = backtest_start(weekly, min_train=grid["min_train"], **settings)
        calibration = rolling_backtest(weekly.iloc[:cutoff], models, **grid)
        original, scaled, counts = compare_bands(test, calibration, scale)
        for method, cases in ((SPLIT, original), (SCALED, scaled)):
            report = metrics(cases, weekly=weekly).join(counts, on=KEYS)
            if (
                report["h"].tolist() != list(range(1, plan["horizon"] + 1))
                or not report["n"].eq(report["interval_n"]).all()
                or report["n"].sum() != len(test)
            ):
                raise ValueError(
                    f"Incomplete paired intervals for {method} in {window}"
                )
            for reason in FALLBACKS:
                fallback_n = (
                    cases["fallback"]
                    .eq(reason)
                    .groupby([cases[key] for key in KEYS])
                    .sum()
                )
                report = report.join(fallback_n.rename(f"fallback_{reason}_n"), on=KEYS)
            report["fallback_n"] = report[
                [f"fallback_{reason}_n" for reason in FALLBACKS]
            ].sum(axis=1)
            report["calibration_n"] = report[
                "split_calibration_n" if method == SPLIT else "scaled_calibration_n"
            ]
            reports.append(
                report.assign(
                    method=method,
                    window=window,
                    first_test_origin=test["origin"].min(),
                    calibration_through=calibration["target_week"].max(),
                )
            )
    summary = pd.concat(reports, ignore_index=True)
    summary["coverage_qualifies"] = summary["coverage_80"].between(0.75, 0.85)
    summary["coverage_qualifies_both_windows"] = summary.groupby(["method", "h"])[
        "coverage_qualifies"
    ].transform("all")
    return summary


def run(results_dir: Path):
    started = time.monotonic()
    as_of = datetime.now(timezone.utc).isoformat()
    comparison_id = uuid4().hex
    run_ids = {method: f"{comparison_id}-{method}" for method in (SPLIT, SCALED)}
    models = [Naive()]
    raw_path = config.RAW_FILE
    base = comparison_plan(raw_path, models, ["naive"], config.BACKTEST_STEP, False)
    base.update(
        comparison_id=comparison_id,
        comparison_runs=run_ids,
        trial_budget=2,
        selection="Fixed defaults. No data-driven selection or test coverage tuning.",
        decision_rule="Report 75–85% inclusive coverage and all pinball losses by horizon and window.",
        stop_rule="Score both windows once per method, then stop.",
    )
    scaled_settings = {
        "version": "trailing-sample-volatility-v1",
        "return_weeks": RETURN_WEEKS,
        "minimum_returns": MIN_RETURNS,
        "minimum_scaled_residuals_per_window_horizon": MIN_RESIDUALS,
        "scale": "Sample standard deviation of one-week log returns with adjacent observed positive finite prices.",
        "cutoff": "Calibration target strictly before first test origin in the window.",
        "quantile_fit": "Use finite (actual minus point) divided by positive finite origin scale per window and horizon. Multiply each residual quantile by issuance scale and add the unchanged point.",
        "fallback": "Use original split quantiles. Count first applicable reason in order.",
        "fallback_order": list(FALLBACKS),
    }
    runs = {}
    for method, run_id in run_ids.items():
        plan = {**base, "method": method}
        if method == SCALED:
            plan.update(calibration=scaled_settings)
        manifest = {
            "version": 1,
            "run_id": run_id,
            "as_of": as_of,
            "plan": plan,
            "kind": "new_candidate",
            "replay_of": None,
            "attempt": 1,
        }
        directory = run_directory(results_dir, run_id)
        directory.mkdir(parents=True)
        save_manifest(directory, manifest, "planned")
        runs[method] = (directory, manifest)

    try:
        raw = RAW_AUCTIONS.validate(load_raw(raw_path))
        clean = CLEAN_AUCTIONS.validate(clean_auctions(raw))
        weekly = WEEKLY_SERIES.validate(weekly_series(clean))
        through = str(weekly.index[-1].date())
        summary = _score(weekly, models, base)
        if input_hashes(raw_path, models) != base["inputs"]:
            raise ValueError("Input hashes changed during evaluation")
        summary = summary.assign(
            comparison_id=comparison_id,
            run_id=summary["method"].map(run_ids),
            reference_run_id=run_ids[SPLIT],
            data_through=through,
        )
        generated_at = datetime.now(timezone.utc).isoformat()
        for method, (_, manifest) in runs.items():
            write_results(
                results_dir,
                summary.loc[summary["method"].eq(method)],
                ["naive"],
                {**manifest["plan"], "data_through": through},
                generated_at,
                manifest=manifest,
                model_parameters=base["model_parameters"],
            )
        output = results_dir / "calibration_comparison.csv"
        with TemporaryDirectory(dir=results_dir) as scratch:
            staged = Path(scratch) / output.name
            summary.to_csv(staged, index=False)
            staged.replace(output)
        for directory, manifest in runs.values():
            report = results_dir / "metrics" / f"{manifest['run_id']}.csv"
            save_manifest(
                directory,
                manifest,
                "complete",
                data_through=through,
                generated_at=generated_at,
                comparison_sha256=digest(output),
                metrics_sha256=digest(report),
            )
    except Exception as error:
        for directory, manifest in runs.values():
            save_manifest(
                directory, manifest, "failed", error=f"{type(error).__name__}: {error}"
            )
        raise
    print(
        f"{len(weekly)} weeks through {through}; {len(summary)} comparison rows in {time.monotonic() - started:.2f}s"
    )
    for method, run_id in run_ids.items():
        print(f"{method}: {run_id}")
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR)
    run(parser.parse_args().results_dir)
