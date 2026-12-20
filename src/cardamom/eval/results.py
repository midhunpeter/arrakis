"""Persist evaluation reports and append completed model trials."""

import csv
import json
import re
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pandas as pd

from .manifest import atomic_json


def run_directory(results, run_id):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", run_id):
        raise ValueError("Invalid run ID")
    return results / "runs" / run_id


@contextmanager
def run_lock(path):
    import fcntl

    path.mkdir(parents=True, exist_ok=True)
    with (path / ".run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def save_manifest(directory, manifest, status, **fields):
    manifest.update(status=status, **fields)
    atomic_json(directory / "manifest.json", manifest)


def write_results(
    path: Path,
    scores: pd.DataFrame,
    model_names: list[str],
    settings: dict,
    generated_at: str,
    *,
    manifest: dict | None = None,
    model_parameters: dict[str, dict] | None = None,
) -> str:
    """Store one report per run and one trial per model and configuration."""
    import fcntl

    run_id = manifest["run_id"] if manifest else uuid4().hex
    if manifest:
        if manifest["status"] != "planned" or set(model_names) != set(
            manifest["plan"]["expected_roster"]
        ):
            raise ValueError("Result roster differs from planned comparison")
        scores = scores.assign(run_id=run_id)
    output = path / "metrics"
    output.mkdir(parents=True, exist_ok=True)
    report = output / f"{run_id}.csv"
    pending = report.with_suffix(".tmp")
    try:
        scores.to_csv(pending, index=False)
        pending.replace(report)
    finally:
        pending.unlink(missing_ok=True)

    if manifest and manifest["kind"] == "deterministic_replay":
        return run_id

    model_parameters = model_parameters or {}
    with (path / "trials.csv").open("a+", encoding="utf-8", newline="") as trials:
        fcntl.flock(trials, fcntl.LOCK_EX)
        trials.seek(0)
        recorded = {
            row["model"]: row
            for row in csv.DictReader(trials)
            if row["run_id"] == run_id
        }
        trials.seek(0, 2)
        writer = csv.writer(trials, lineterminator="\n")
        if trials.tell() == 0:
            writer.writerow(["run_id", "generated_at", "model", "config"])
        for model in model_names:
            configuration = settings
            if model in model_parameters:
                configuration = {
                    **settings,
                    "model_parameters": model_parameters[model],
                }
            if model in recorded:
                if json.loads(recorded[model]["config"]) != json.loads(
                    json.dumps(configuration)
                ):
                    raise ValueError("Conflicting trial configuration on retry")
                continue
            writer.writerow(
                (run_id, generated_at, model, json.dumps(configuration, sort_keys=True))
            )
    return run_id
