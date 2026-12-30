"""Validate the complete archived edition before an offline selection."""

import json

import numpy as np
import pandas as pd

from . import config
from .dashboard_data import forecast_records
from .data.schema import WEEKLY_SERIES
from .eval.gate import promotion_gate
from .eval.manifest import WEEKLY_ISSUE, validate_comparison

_FILES = {
    "auctions_clean.csv",
    "daily.csv",
    "weekly.csv",
    "data_quality.csv",
    "backtest.csv",
    "metrics.csv",
    "forecast.csv",
    "calibration.csv",
    "forecast_page.json",
}


def _validate_quality(snapshot, cutoff):
    auctions = pd.read_csv(snapshot.path / "auctions_clean.csv", parse_dates=["date"])
    daily = pd.read_csv(snapshot.path / "daily.csv", parse_dates=["date"])
    report = pd.read_csv(snapshot.path / "data_quality.csv", dtype={"value": str})
    summary = report.loc[report.section.eq("summary")].set_index("metric").value
    counts = [
        "raw_rows",
        "clean_rows",
        "duplicates_removed",
        "price_min_zero_rows",
        "price_min_missing_rows",
        "qty_sold_over_arrived_rows",
        "repaired_rows",
        "imputed_weeks",
    ]
    if not summary.index.is_unique or set(summary.index) != {
        *counts,
        "last_complete_week",
    }:
        raise ValueError("Incomplete data-quality summary")
    n = {key: int(summary[key]) for key in counts}
    valid_days = auctions.loc[auctions.valid].groupby("date").size()
    if (
        min(n.values()) < 0
        or n["clean_rows"] != len(auctions)
        or n["raw_rows"] != n["clean_rows"] + n["duplicates_removed"]
        or n["imputed_weeks"] != snapshot.weekly.imputed.sum()
        or n["repaired_rows"]
        != report.loc[report.section.eq("repairs"), "row"].nunique()
        or summary["last_complete_week"] != cutoff.date().isoformat()
        or auctions.date.max() > cutoff
        or not daily.set_index("date").n_auctions.equals(valid_days)
        or not (np.isfinite(daily.price) & daily.price.gt(0)).all()
    ):
        raise ValueError("Data-quality summary contradicts the archived data")


def _validate_coverage(bundle, forecast, comparison, scores, calibrations):
    bands = forecast[["price_lo", "price_q50", "price_hi"]]
    probabilities = forecast[["p_up_lo", "p_up", "p_up_hi"]]
    # Wilson endpoints can differ from exact 0/1 by floating point roundoff.
    if (
        bundle["nominal_coverage"] != config.INTERVAL[1] - config.INTERVAL[0]
        or not bands.gt(0).all().all()
        or not bands.price_q50.between(bands.price_lo, bands.price_hi).all()
        or not (probabilities.ge(0) & probabilities.le(1)).all().all()
        or not probabilities.p_up.between(
            probabilities.p_up_lo - 1e-14, probabilities.p_up_hi + 1e-14
        ).all()
    ):
        raise ValueError("Incomplete or invalid forecast uncertainty fields")
    expected = promotion_gate(scores).set_index(["model", "h"]).sort_index()
    actual = comparison.set_index(["model", "h"]).sort_index()
    for window in config.BACKTEST_WINDOWS:
        rows = scores[scores.window.eq(window)].set_index(["model", "h"]).sort_index()
        expected_counts = calibrations[window].groupby(["model", "h"]).size()
        if (
            not rows.coverage_80.between(0, 1).all()
            or not rows.calibration_n.eq(expected_counts).all()
            or not rows.calibration_n.gt(0).all()
            or not rows.n.gt(0).all()
            or not actual[f"scored_n_{window}"].eq(rows.n).all()
            or not actual[f"interval_n_{window}"].eq(rows.interval_n).all()
            or not actual[f"calibration_n_{window}"].eq(rows.calibration_n).all()
        ):
            raise ValueError(f"Incomplete or invalid coverage counts for {window}")
    pd.testing.assert_frame_equal(
        actual[expected.columns], expected, check_dtype=False, atol=1e-12, rtol=0
    )
    expected_counts = actual["calibration_n_recent_3y"]
    if (
        not forecast.set_index(["model", "h"])
        .calibration_n.sort_index()
        .eq(expected_counts)
        .all()
    ):
        raise ValueError("Forecast calibration counts differ from the comparison")


def validate_snapshot(snapshot, cutoff, expected_plan, now):
    manifest = snapshot.manifest
    plan = manifest["plan"]
    hashes = manifest["artifact_sha256"]
    if (
        manifest["kind"] != "offline_refresh"
        or manifest["weekly_issue"] != WEEKLY_ISSUE
        or snapshot.cutoff != cutoff.date()
        or snapshot.available > now
        or plan != expected_plan
        or set(manifest["files"]) != _FILES
        or {key: value for key, value in hashes.items() if key != "meta.json"}
        != manifest["files"]
    ):
        raise ValueError("Run manifest does not match the frozen refresh")
    # Verify every archived file before interpreting content or copying it.
    for name in hashes:
        snapshot._read(name)
    meta = json.loads((snapshot.path / "meta.json").read_bytes())
    bundle = json.loads((snapshot.path / "forecast_page.json").read_bytes())
    snapshot.forecasts()  # Check the bundle against the manifest and the S1 contract.
    if (
        meta["manifest_version"] != manifest["version"]
        or meta["files"] != manifest["files"]
        or meta["windows"] != list(config.BACKTEST_WINDOWS)
        or meta["backtest_step"] != config.BACKTEST_STEP
        or meta["interval"] != list(config.INTERVAL)
        or not np.isclose(
            meta["last_price"], snapshot.weekly.price.iloc[-1], rtol=0, atol=1e-9
        )
        or any(
            bundle.get(field) != value
            for field, value in meta.items()
            if field != "files"
        )
    ):
        raise ValueError("Dashboard metadata differs from the frozen run")
    WEEKLY_SERIES.validate(snapshot.weekly)
    _validate_quality(snapshot, cutoff)
    _, forecast, comparison = forecast_records(bundle, snapshot.weekly)

    def read(name, **kwargs):
        return pd.read_csv(snapshot.path / name, **kwargs)

    def windows(name):
        data = read(name, parse_dates=["origin", "target_week"])
        return dict(list(data.groupby("window")))

    backtests, calibrations = windows("backtest.csv"), windows("calibration.csv")
    if meta["n_backtest_rows"] != sum(len(frame) for frame in backtests.values()):
        raise ValueError("Dashboard metadata has a different backtest count")
    scores = read("metrics.csv")
    validate_comparison(
        plan, snapshot.weekly, backtests, scores, read("forecast.csv"), calibrations
    )
    _validate_coverage(bundle, forecast, comparison, scores, calibrations)
