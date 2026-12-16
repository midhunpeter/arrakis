"""Persist evaluation reports and append completed model trials."""

import csv
import json
from pathlib import Path
from uuid import uuid4

import pandas as pd


def write_results(
    path: Path,
    scores: pd.DataFrame,
    model_names: list[str],
    settings: dict,
    generated_at: str,
    *,
    model_parameters: dict[str, dict] | None = None,
) -> str:
    """Store one report per run and one trial per model and configuration."""
    import fcntl

    run_id = uuid4().hex
    output = path / "metrics"
    output.mkdir(parents=True, exist_ok=True)
    report = output / f"{run_id}.csv"
    pending = report.with_suffix(".tmp")
    try:
        scores.to_csv(pending, index=False)
        pending.replace(report)
    finally:
        pending.unlink(missing_ok=True)

    model_parameters = model_parameters or {}
    with (path / "trials.csv").open("a+", encoding="utf-8", newline="") as trials:
        fcntl.flock(trials, fcntl.LOCK_EX)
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
            writer.writerow(
                (run_id, generated_at, model, json.dumps(configuration, sort_keys=True))
            )
    return run_id
