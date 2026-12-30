"""Rehearse an auction refresh using numbered HTML fixtures and a fixed clock."""

import argparse
import fcntl
import hashlib
import json
import shutil
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import pandas as pd

from . import config, pipeline
from .dashboard_data import selected_snapshot
from .data.schema import RAW_AUCTIONS
from .eval.manifest import (
    WEEKLY_ISSUE,
    atomic_json,
    comparison_plan,
    digest,
)
from .ingest.fetch import HARD_PAGE_CAP, discover_new
from .ingest.parse import parse_export
from .ingest.store import append_batch, read_store, row_keys
from .ledger import Ledger, Snapshot
from .refresh_validation import validate_snapshot


@contextmanager
def _writer(state):
    state.parent.mkdir(parents=True, exist_ok=True)
    with state.with_name(f".{state.name}.refresh.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError(f"Another refresh writer owns {state}") from error
        yield


def restore(source, target, seed_path=config.RAW_FILE):
    """Restore a single authoritative checkpoint into an empty private state root."""
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target or source in target.parents or target in source.parents:
        raise ValueError("Restore requires separate source and destination roots")
    with _writer(target):
        marker = {"source": str(source), "seed_sha256": digest(seed_path)}
        if target.exists() and any(target.iterdir()):
            saved = target / "restore.json"
            if saved.exists() and json.loads(saved.read_text()) == marker:
                return
            raise ValueError("Restore destination must be empty")
        with (
            _writer(source),
            tempfile.TemporaryDirectory(dir=target.parent) as temporary,
        ):
            identity = json.loads((source / "state.json").read_text())
            if identity["seed_sha256"] != marker["seed_sha256"]:
                raise ValueError("Restore seed differs from the checkpoint")
            staged = Path(temporary) / "state"
            shutil.copytree(
                source,
                staged,
                ignore=shutil.ignore_patterns(
                    "raw", "ledger.sqlite3*", ".run.lock", ".stage-*", "*.tmp"
                ),
            )
            seed, _ = parse_export(seed_path)
            append_batch(staged / "raw/store", seed, read_store(source / "raw/store"))
            ledger = source / "ledger.sqlite3"
            if ledger.exists():
                with (
                    closing(
                        sqlite3.connect(f"{ledger.as_uri()}?mode=ro", uri=True)
                    ) as db,
                    closing(sqlite3.connect(staged / ledger.name)) as copy,
                ):
                    db.backup(copy)
            if (staged / "artifacts/current.json").is_file():
                directory, meta = selected_snapshot(staged / "artifacts")
                _verify_edition(
                    directory,
                    {**meta["files"], "meta.json": digest(directory / "meta.json")},
                )
            atomic_json(staged / "restore.json", marker)
            staged.replace(target)


def _verify_edition(directory, hashes):
    if {path.name for path in directory.iterdir()} != set(hashes):
        raise ValueError("Dashboard edition has an unexpected file set")
    for name, expected in hashes.items():
        if digest(directory / name) != expected:
            raise ValueError(f"Dashboard edition has an invalid hash for {name}")


def _stage_edition(artifacts, snapshot):
    editions = artifacts / "snapshots"
    editions.mkdir(parents=True, exist_ok=True)
    edition = editions / snapshot.run_id
    hashes = snapshot.manifest["artifact_sha256"]
    if not edition.exists():
        with tempfile.TemporaryDirectory(prefix=".stage-", dir=editions) as temporary:
            stage = Path(temporary)
            for name in hashes:
                shutil.copyfile(snapshot.path / name, stage / name)
            _verify_edition(stage, hashes)
            stage.replace(edition)
    _verify_edition(edition, hashes)
    return {"run_id": snapshot.run_id, "meta_sha256": hashes["meta.json"]}


def _refresh(
    state, seed_path, models, get_page, clock, now, max_pages, record, attempt
):
    identity = {"version": 1, "seed_sha256": digest(seed_path), "models": models}
    identity_path = state / "state.json"
    if identity_path.exists():
        if json.loads(identity_path.read_text()) != identity:
            raise ValueError(
                "Seed or model roster differs from the frozen refresh state"
            )
    else:
        atomic_json(identity_path, identity)

    local_day = pd.Timestamp(now.astimezone(ZoneInfo(WEEKLY_ISSUE["timezone"])).date())
    cutoff = local_day - timedelta(days=local_day.day_of_week + 1)
    record["expected_cutoff"] = cutoff.date().isoformat()
    artifacts, results, store = (
        state / "artifacts",
        state / "results",
        state / "raw/store",
    )
    selection = artifacts / "current.json"
    active = selected_snapshot(artifacts)[1] if selection.exists() else None
    if active:
        record["prior_selection"] = {
            "run_id": active["run_id"],
            "data_through": active["data_through"],
        }
    if active and (
        cutoff < pd.Timestamp(active["data_through"])
        or now < datetime.fromisoformat(active["generated_at"])
    ):
        raise ValueError("Refresh clock precedes the selected snapshot")

    seed, _ = parse_export(seed_path)
    saved = read_store(store)
    newest = (
        max(seed.date.max(), saved.date.max()) if not saved.empty else seed.date.max()
    )
    overlap = (
        min(seed.date.max(), cutoff)
        if active is None
        else pd.Timestamp(active["data_through"]) - timedelta(weeks=1)
    )
    pages = record["source_pages"] = {}

    def saved_page(number):
        response = get_page(number)
        pages[str(number)] = hashlib.sha256(response.encode()).hexdigest()
        return response

    additions = discover_new(
        set(row_keys(seed)) | set(row_keys(saved)),
        saved_page,
        max_pages,
        overlap_by=overlap,
        newest_at_least=newest,
        as_of=local_day,
    )
    if not additions.empty:
        RAW_AUCTIONS.validate(additions)
        newest = max(newest, additions.date.max())
    record["added_rows"] = append_batch(store, seed, additions)
    record["newest_auction"] = newest.date().isoformat()
    if newest < cutoff:
        raise ValueError(
            f"Stale auction data through {newest.date()}; expected {cutoff.date()}"
        )

    forecasters = pipeline._evaluation_models(models, False)
    if [model.name for model in forecasters] != models:
        raise ValueError("Actual model roster differs from planned comparison")
    plan = comparison_plan(
        seed_path,
        forecasters,
        models,
        config.BACKTEST_STEP,
        False,
        store_path=store,
        through=cutoff,
    )
    run_id = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    record["run_id"] = run_id
    atomic_json(attempt, record)
    if active and active["run_id"] == run_id:
        directory, _ = selected_snapshot(artifacts)
        hashes = Snapshot(results, run_id).manifest["artifact_sha256"]
        _verify_edition(directory, hashes)
        return "unchanged"

    def pipeline_clock():
        return clock().isoformat(timespec="microseconds")

    pipeline.run(
        seed_path,
        model_names=models,
        verbose=False,
        run_id=run_id,
        run_kind="offline_refresh",
        results_dir=results,
        store_path=store,
        through=cutoff,
        clock=pipeline_clock,
        legacy=False,
    )
    snapshot = Snapshot(results, run_id)
    validate_snapshot(snapshot, cutoff, plan, clock())
    pointer = _stage_edition(artifacts, snapshot)
    ledger = Ledger(state / "ledger.sqlite3", results, clock=clock)
    # Retain the first rehearsal at each cutoff, including when a later source
    # revision warrants a new dashboard edition for the same week.
    if not any(
        issue["origin"] == record["expected_cutoff"] and issue["status"] == "replay"
        for issue in ledger.inspect()["issues"]
    ):
        ledger.issue(record["expected_cutoff"], run_id, replay=True)
    atomic_json(selection, pointer)
    return "selected"


def refresh(state, seed_path, models, get_page, *, clock, max_pages=HARD_PAGE_CAP):
    """Ingest fixtures, validate an official weekly comparison and select one edition."""
    state, seed_path = Path(state).resolve(), Path(seed_path).resolve()
    if not models or "naive" not in models or len(set(models)) != len(models):
        raise ValueError("Provide a unique frozen model roster including naive")
    models = ["naive", *(name for name in models if name != "naive")]
    now = clock()
    if now.utcoffset() is None:
        raise ValueError("The refresh clock must include a timezone")
    with _writer(state):
        attempts = state / "attempts"
        attempts.mkdir(parents=True, exist_ok=True)
        for previous in attempts.glob("*.json"):
            saved = json.loads(previous.read_text())
            if saved["status"] == "running":
                atomic_json(previous, {**saved, "status": "interrupted"})
        attempt = attempts / f"{uuid4().hex}.json"
        record = {"status": "running", "as_of": now.isoformat()}
        atomic_json(attempt, record)
        try:
            record["status"] = _refresh(
                state,
                seed_path,
                models,
                get_page,
                clock,
                now,
                max_pages,
                record,
                attempt,
            )
        except Exception as error:
            atomic_json(
                attempt,
                {
                    **record,
                    "status": "failed",
                    "error": f"{type(error).__name__}: {error}",
                },
            )
            raise
        atomic_json(attempt, record)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state", type=Path, required=True, help="Private refresh state directory"
    )
    parser.add_argument("--seed", type=Path, default=config.RAW_FILE)
    parser.add_argument(
        "--fixtures",
        type=Path,
        required=True,
        help="Directory of page-1.html, page-2.html, etc.",
    )
    parser.add_argument(
        "--now",
        type=datetime.fromisoformat,
        required=True,
        help="Fixed ISO timestamp with offset",
    )
    parser.add_argument(
        "--models", nargs="+", required=True, help="Frozen roster, including naive"
    )
    parser.add_argument("--max-pages", type=int, default=HARD_PAGE_CAP)
    parser.add_argument(
        "--restore-from",
        type=Path,
        help="Restore this checkpoint into an empty state before refreshing",
    )
    args = parser.parse_args()
    try:
        if args.restore_from:
            restore(args.restore_from, args.state, args.seed)
        result = refresh(
            args.state,
            args.seed,
            args.models,
            lambda number: (args.fixtures / f"page-{number}.html").read_text(
                encoding="utf-8"
            ),
            clock=lambda: args.now,
            max_pages=args.max_pages,
        )
    except Exception as error:
        parser.exit(1, f"Offline refresh failed: {error}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
