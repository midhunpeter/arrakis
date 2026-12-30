"""End-to-end pipeline:  raw export -> clean -> weekly series -> backtest -> forecast -> artifacts.

python -m cardamom.pipeline                # default models, both evaluation windows
python -m cardamom.pipeline --legacy       # original run and output columns
python -m cardamom.pipeline --fast         # fewer backtest origins (~4x quicker)
python -m cardamom.pipeline --models naive ridge gbm chronos
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd

from . import config
from .data import clean_auctions, daily_series, weekly_series
from .data.clean import load_raw_with_repairs
from .data.quality import build_quality_report, write_quality_report
from .data.schema import CLEAN_AUCTIONS, RAW_AUCTIONS, WEEKLY_SERIES
from .eval.backtest import backtest_start, rolling_backtest
from .eval.baselines import Momentum, SeasonalNaive
from .eval.gate import promotion_gate
from .eval.intervals import (
    forecast_table,
    split_calibrated_backtest,
    split_forecast_table,
)
from .eval.manifest import (
    WEEKLY_ISSUE,
    atomic_json,
    comparison_plan,
    digest,
    input_hashes,
    validate_comparison,
)
from .eval.metrics import metrics
from .eval.results import run_directory, run_lock, save_manifest, write_results
from .models import get_models


def _expected_roster(model_names, legacy):
    if legacy:
        return list(dict.fromkeys(model_names or config.DEFAULT_MODELS))
    names = model_names or [*config.DEFAULT_MODELS, *config.EVALUATION_BASELINES]
    return list(dict.fromkeys(["naive", *names]))


def _evaluation_models(model_names, legacy):
    names = _expected_roster(model_names, legacy)
    baselines = {baseline.name: baseline for baseline in (SeasonalNaive, Momentum)}
    models = {
        model.name: model
        for model in get_models([name for name in names if name not in baselines])
    }
    return [baselines[name]() if name in baselines else models[name] for name in names]


def _evaluate(weekly, models, step, legacy, verbose):
    windows = (
        {"recent_3y": config.BACKTEST_WINDOWS["recent_3y"]}
        if legacy
        else config.BACKTEST_WINDOWS
    )
    backtests, calibrations, scores = {}, {}, []
    for name, settings in windows.items():
        prefix = "backtest" if legacy else f"backtest ({name})"

        def progress(k, n):
            print(f"\r{prefix}: origin {k}/{n}", end="", flush=True)

        bt = rolling_backtest(
            weekly,
            models,
            step=step,
            progress=progress if verbose else None,
            **settings,
        )
        if verbose:
            print()
        if not legacy:
            cutoff = backtest_start(weekly, **settings)
            calibration = rolling_backtest(weekly.iloc[:cutoff], models, step=step)
            calibrations[name] = calibration
            bt = split_calibrated_backtest(bt, calibration)
        backtests[name] = bt
        score = metrics(bt, weekly=weekly, legacy=legacy).assign(window=name)
        if not legacy:
            counts = calibration.groupby(["model", "h"]).size().rename("calibration_n")
            score = score.join(counts, on=["model", "h"])
            score["calibration_through"] = calibration["target_week"].max()
        scores.append(score)
    return backtests, scores, calibrations


def _score_and_stage(
    raw_path, models, plan, manifest, stage, verbose, store_path, through, now
):
    raw, repairs = load_raw_with_repairs(raw_path, store_path=store_path)
    RAW_AUCTIONS.validate(raw)
    if through is not None:
        if raw.date.max() < through:
            raise ValueError("Auction data does not reach the requested Sunday")
        raw = raw[raw.date.le(through)]
        source_rows = set(raw.index + 2)
        repairs = [repair for repair in repairs if repair["row"] in source_rows]
    clean = clean_auctions(raw)
    CLEAN_AUCTIONS.validate(clean)
    daily, weekly = daily_series(clean), weekly_series(clean, through=through)
    WEEKLY_SERIES.validate(weekly)
    if through is not None and (weekly.index[-1] != through or weekly.imputed.iloc[-1]):
        raise ValueError("Requested Sunday has no observed weekly index")
    if verbose:
        print(
            f"data: {len(raw):,} raw rows, {len(clean):,} clean rows, {len(weekly)} weeks"
        )

    legacy, step = plan["legacy"], plan["step"]
    backtests, scores, calibrations = _evaluate(weekly, models, step, legacy, verbose)
    reported = pd.concat(scores, ignore_index=True)
    if legacy:
        bt = backtests["recent_3y"]
        mets = reported.drop(columns="window")
        fc = forecast_table(weekly, models, bt)
    else:
        bt = pd.concat(
            [frame.assign(window=name) for name, frame in backtests.items()],
            ignore_index=True,
        )
        mets = reported
        fc = split_forecast_table(weekly, models, calibrations["recent_3y"])

    validate_comparison(plan, weekly, backtests, reported, fc, calibrations)
    if (
        input_hashes(raw_path, models, store_path=store_path, through=through)
        != plan["inputs"]
    ):
        raise ValueError("Input hashes changed during evaluation")
    clean.to_csv(stage / "auctions_clean.csv", index=False)
    daily.to_csv(stage / "daily.csv")
    weekly.to_csv(stage / "weekly.csv")
    write_quality_report(
        build_quality_report(raw, clean, weekly, repairs), stage / "data_quality.csv"
    )
    bt.to_csv(stage / "backtest.csv", index=False)
    mets.to_csv(stage / "metrics.csv", index=False)
    fc.to_csv(stage / "forecast.csv", index=False)
    if calibrations:
        pd.concat(
            [df.assign(window=name) for name, df in calibrations.items()],
            ignore_index=True,
        ).to_csv(stage / "calibration.csv", index=False)
    hashes = {p.name: digest(p) for p in stage.iterdir()}
    meta = {
        "run_id": manifest["run_id"],
        "manifest_version": manifest["version"],
        "status": "complete",
        "generated_at": now(),
        "as_of": manifest["as_of"],
        "data_through": str(weekly.index[-1].date()),
        "last_price": float(weekly.price.iloc[-1]),
        "models": plan["expected_roster"],
        "horizon_weeks": plan["horizon"],
        "windows": list(plan["windows"]),
        "backtest_weeks": config.BACKTEST_WEEKS,
        "backtest_step": step,
        "interval": list(config.INTERVAL),
        "n_backtest_rows": len(bt),
    }
    if not legacy:
        counts = mets.pivot(
            index=["model", "h"],
            columns="window",
            values=["n", "interval_n", "calibration_n"],
        )
        counts.columns = [
            f"{'scored_n' if field == 'n' else field}_{window}"
            for field, window in counts.columns
        ]
        comparison = promotion_gate(mets).join(counts, on=["model", "h"])
        bundle = {
            **meta,
            "forecast_version": 2,
            "nominal_coverage": config.INTERVAL[1] - config.INTERVAL[0],
            "forecast": json.loads(
                fc.rename(columns={"price_med": "price_point"}).to_json(
                    orient="records", date_format="iso", double_precision=15
                )
            ),
            "comparison": json.loads(
                comparison.to_json(orient="records", double_precision=15)
            ),
        }
        atomic_json(stage / "forecast_page.json", bundle)
        hashes["forecast_page.json"] = digest(stage / "forecast_page.json")
    atomic_json(stage / "meta.json", {**meta, "files": hashes})
    return (weekly, bt, mets, fc), reported, hashes


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _check_refresh_roster(roster, current):
    if "forecast_page.json" in current.get("files", {}):
        expected = set(current["models"])
    elif (
        not current.get("run_id")
        and (config.ARTIFACT_DIR / "forecast_page.json").exists()
    ):
        historical = json.loads(
            (config.ARTIFACT_DIR / "forecast_page.json").read_text()
        )
        expected = {row["model"] for row in historical["forecast"]}
    else:
        return
    if expected != set(roster):
        raise ValueError("Refresh would replace the published model roster")


def _publish(directory, manifest):
    """Copy completed files atomically, then switch the metadata read by consumers."""
    if manifest["kind"] not in {"scheduled_refresh", "legacy_reference"}:
        return
    snapshot = directory / "snapshot"
    with run_lock(config.ARTIFACT_DIR):
        meta = config.ARTIFACT_DIR / "meta.json"
        current = json.loads(meta.read_text()) if meta.exists() else {}
        if (
            manifest["kind"] == "legacy_reference"
            and current
            and current.get("run_id") != manifest["run_id"]
        ):
            return
        if "forecast_page.json" in current.get("files", {}):
            if current["as_of"] > manifest["as_of"]:
                return
        if manifest["kind"] == "scheduled_refresh":
            _check_refresh_roster(manifest["plan"]["expected_roster"], current)
        files = [*manifest["files"], "meta.json"]
        for name in files:
            if digest(snapshot / name) != manifest["artifact_sha256"][name]:
                raise ValueError(f"Archived artifact changed: {name}")
        marker = config.ARTIFACT_DIR / ".publishing.json"
        atomic_json(marker, {"run_id": manifest["run_id"]})
        for name in files:
            if name == "calibration.csv":
                continue
            target = (
                config.PROCESSED_DIR
                if name in {"weekly.csv", "daily.csv", "auctions_clean.csv"}
                else config.ARTIFACT_DIR
            )
            target.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target, delete=False) as temporary:
                pending = Path(temporary.name)
            try:
                shutil.copyfile(snapshot / name, pending)
                pending.replace(target / name)
            finally:
                pending.unlink(missing_ok=True)
        marker.unlink()


def _read_snapshot(directory, manifest):
    snapshot = directory / "snapshot"
    for name, expected in manifest["artifact_sha256"].items():
        if digest(snapshot / name) != expected:
            raise ValueError(f"Archived artifact changed: {name}")
    return (
        pd.read_csv(
            snapshot / "weekly.csv", index_col="week_end", parse_dates=["week_end"]
        ),
        pd.read_csv(snapshot / "backtest.csv", parse_dates=["origin", "target_week"]),
        pd.read_csv(snapshot / "metrics.csv"),
        pd.read_csv(snapshot / "forecast.csv", parse_dates=["week_end"]),
    )


def run(
    raw_path=config.RAW_FILE,
    model_names=None,
    step=config.BACKTEST_STEP,
    verbose=True,
    *,
    legacy=None,
    run_id=None,
    run_kind=None,
    replay_of=None,
    results_dir=None,
    store_path=None,
    through=None,
    clock=None,
):
    legacy = config.LEGACY if legacy is None else legacy
    kind = run_kind or (
        "deterministic_replay"
        if replay_of
        else "new_candidate"
        if (model_names or step != config.BACKTEST_STEP) and not legacy
        else "scheduled_refresh"
    )
    if kind not in {
        "scheduled_refresh",
        "new_candidate",
        "deterministic_replay",
        "offline_refresh",
    }:
        raise ValueError("Unknown run kind")
    if (kind == "deterministic_replay") != bool(replay_of):
        raise ValueError("Deterministic replay requires --replay-of")
    if legacy and kind == "scheduled_refresh":
        kind = "legacy_reference"
    if kind == "offline_refresh":
        if (
            legacy
            or step != config.BACKTEST_STEP
            or through is None
            or store_path is None
        ):
            raise ValueError(
                "Offline refresh requires the official comparison and a closed cutoff"
            )
    results_dir = config.RESULTS_DIR if results_dir is None else results_dir
    run_id = run_id or uuid4().hex
    directory = run_directory(results_dir, run_id)
    with run_lock(directory):
        return _run_locked(
            directory,
            run_id,
            kind,
            replay_of,
            raw_path,
            model_names,
            step,
            legacy,
            verbose,
            results_dir,
            store_path,
            through,
            clock or _now,
        )


def _run_locked(
    directory,
    run_id,
    kind,
    replay_of,
    raw_path,
    model_names,
    step,
    legacy,
    verbose,
    results_dir,
    store_path,
    through,
    now,
):
    t0 = time.monotonic()
    manifest_path = directory / "manifest.json"
    prior = json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    source = None
    if replay_of:
        source = json.loads(
            (run_directory(results_dir, replay_of) / "manifest.json").read_text()
        )
        if source["status"] != "complete":
            raise ValueError("Replay source must be a completed run")
    roster = _expected_roster(model_names, legacy)
    requested = {
        "roster": roster,
        "raw": digest(Path(raw_path)) if kind == "offline_refresh" else str(raw_path),
        "legacy": legacy,
        "step": step,
    }
    try:
        models = _evaluation_models(model_names, legacy)
        if kind == "offline_refresh" and [model.name for model in models] != roster:
            raise ValueError("Actual model roster differs from planned comparison")
        plan = comparison_plan(
            raw_path,
            models,
            roster,
            step,
            legacy,
            store_path=store_path,
            through=through,
        )
    except Exception as error:
        if not prior:
            save_manifest(
                directory,
                {
                    "version": 1,
                    "weekly_issue": WEEKLY_ISSUE,
                    "run_id": run_id,
                    "kind": kind,
                    "replay_of": replay_of,
                    "as_of": now(),
                    "attempt": 1,
                    "plan": None,
                    "requested": requested,
                },
                "failed",
                error=f"{type(error).__name__}: {error}",
            )
        raise
    if prior and (
        (prior["plan"] is not None and prior["plan"] != plan)
        or (prior["plan"] is None and prior["requested"] != requested)
        or prior["kind"] != kind
        or prior["replay_of"] != replay_of
    ):
        raise ValueError("Run ID already has a different plan, code, or input hashes")
    if prior and prior["status"] == "complete":
        _publish(directory, prior)
        return _read_snapshot(directory, prior)
    manifest = {
        "version": 1,
        "weekly_issue": WEEKLY_ISSUE,
        "run_id": run_id,
        "kind": kind,
        "replay_of": replay_of,
        "as_of": prior["as_of"] if prior else source["as_of"] if source else now(),
        "attempt": prior["attempt"] + 1 if prior else 1,
        "plan": plan,
    }
    save_manifest(directory, manifest, "planned")
    try:
        if [model.name for model in models] != roster:
            raise ValueError("Actual model roster differs from planned comparison")
        if source and source["plan"] != plan:
            raise ValueError("Replay plan, code or input hashes differ from source")
        if kind == "scheduled_refresh":
            if step != config.BACKTEST_STEP:
                raise ValueError("A refresh requires the official backtest step")
            meta_path = config.ARTIFACT_DIR / "meta.json"
            active = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            _check_refresh_roster(roster, active)
        with tempfile.TemporaryDirectory(dir=directory) as scratch:
            stage = Path(scratch)
            outputs, reported, hashes = _score_and_stage(
                raw_path,
                models,
                plan,
                manifest,
                stage,
                verbose,
                store_path,
                through,
                now,
            )
            if source:
                csv_hashes = {
                    name: value
                    for name, value in hashes.items()
                    if name.endswith(".csv")
                }
                if csv_hashes != {
                    name: value
                    for name, value in source["files"].items()
                    if name.endswith(".csv")
                }:
                    raise ValueError("Replay outputs differ from source")
            write_results(
                results_dir,
                reported,
                roster,
                {**plan, "run_kind": kind},
                now(),
                manifest=manifest,
                model_parameters=plan["model_parameters"],
            )
            snapshot = directory / "snapshot"
            if (
                snapshot.exists()
            ):  # Recover an interrupted attempt after the staged files were moved.
                shutil.rmtree(snapshot)
            stage.replace(snapshot)
            metadata = json.loads((snapshot / "meta.json").read_text())
            save_manifest(
                directory,
                manifest,
                "complete",
                files=hashes,
                data_through=metadata["data_through"],
                generated_at=metadata["generated_at"],
                artifact_sha256={**hashes, "meta.json": digest(snapshot / "meta.json")},
            )
    except Exception as error:
        save_manifest(
            directory, manifest, "failed", error=f"{type(error).__name__}: {error}"
        )
        raise
    _publish(directory, manifest)
    if verbose:
        print(f"run: {run_id} ({kind}); {time.monotonic() - t0:.1f}s -> {directory}")
    return outputs


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--raw", default=str(config.RAW_FILE))
    ap.add_argument(
        "--models", nargs="+", help="choose models instead of the mode's defaults"
    )
    ap.add_argument(
        "--fast", action="store_true", help="backtest every 8 weeks instead of 4"
    )
    ap.add_argument(
        "--legacy",
        action="store_true",
        default=config.LEGACY,
        help="reproduce the original backtest and artifact formats",
    )
    ap.add_argument("--run-id", help="Explicit ID for retrying the same run")
    ap.add_argument("--run-kind", choices=["scheduled_refresh", "new_candidate"])
    ap.add_argument(
        "--replay-of", help="Re-evaluate a completed run and check output hashes"
    )
    a = ap.parse_args()
    run(
        a.raw,
        a.models,
        step=8 if a.fast else config.BACKTEST_STEP,
        legacy=a.legacy,
        **{
            key: value
            for key, value in vars(a).items()
            if key in {"run_id", "run_kind", "replay_of"} and value is not None
        },
    )


if __name__ == "__main__":
    main()
