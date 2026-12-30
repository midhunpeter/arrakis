import json
import shutil
from datetime import datetime
from html import escape
from pathlib import Path

import pandas as pd
import pytest

from cardamom import config, dashboard_data, pipeline
from cardamom import refresh as rehearsal
from cardamom.eval.manifest import atomic_json, digest
from cardamom.ingest.fetch import IngestionError
from cardamom.ingest.listing import HEADER, parse_page
from cardamom.ingest.store import read_store, row_keys
from cardamom.ledger import Ledger
from tests.test_ledger import archive

MODELS = ["naive", "momentum"]


class Clock:
    now = "2026-12-15T11:00:00+05:30"

    def __call__(self):
        return datetime.fromisoformat(self.now)


def listing(rows, *, truncated=False):
    def tr(values):
        return "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in values) + "</tr>"

    last = len(rows)
    pages = 2 if truncated else 1
    total = last + 1 if truncated else last
    data = [tr((i, *row)) for i, row in enumerate(rows, 1)]
    return (
        '<div id="table-conatainer"><div class="text-warning">'
        f"Page 1 of {pages} pages (displaying 1-{last} of {total} results)</div>"
        f"<table>{tr(HEADER)}{''.join(data)}</table></div>"
    )


@pytest.fixture
def feeds():
    fixtures = sorted((Path(__file__).parent / "fixtures").glob("*_[12].html"))
    rows = []
    for number, fixture in enumerate(fixtures, 1):
        parsed = parse_page(fixture.read_text(), number).rows
        for date, *fields, _ in parsed.itertuples(index=False, name=None):
            rows.append((date.strftime("%d-%b-%Y"), *fields))
    return rows


def auctions(day, name="Fixture Auctions", price=2800):
    return day, name, 100, 40000, 39500, 3350, 0, price


def test_refresh_recovery_and_cold_restore(tmp_path, monkeypatch, feeds):
    state = tmp_path / "private"
    artifacts = state / "artifacts"
    pointer = artifacts / "current.json"
    monkeypatch.setenv("CARDAMOM_SNAPSHOT_DIR", str(artifacts))
    store = state / "raw/store"
    clock = Clock()
    original_seed = digest(config.RAW_FILE)

    def run(html):
        return rehearsal.refresh(
            state, config.RAW_FILE, MODELS, lambda _: html, clock=clock
        )

    first = run(listing(feeds))
    assert (first["status"], first["expected_cutoff"], first["added_rows"]) == (
        "selected",
        "2026-12-13",
        3,
    )
    previous = pointer.read_bytes()
    first_run = first["run_id"]
    assert dashboard_data.load_forecast_data()[1]["run_id"] == first_run
    assert run(listing(feeds))["status"] == "unchanged"
    (batch,) = store.glob("*.parquet")

    clock.now = "2026-12-20T23:59:59+05:30"
    next_rows = [auctions("20-Dec-2026"), auctions("18-Dec-2026"), *feeds]
    partial = run(listing(next_rows))
    assert (partial["status"], partial["added_rows"]) == ("unchanged", 2)
    assert pointer.read_bytes() == previous and len(read_store(store)) == 5
    assert dashboard_data.load_overview_data()[1].index.max() <= pd.Timestamp(
        "2026-12-13"
    )

    clock.now = "2026-12-21T00:00:00+05:30"
    with pytest.raises(IngestionError, match="layout changed"):
        run("<html>upstream error</html>")
    with pytest.raises(IngestionError, match="newest date"):
        run(listing(feeds))
    with monkeypatch.context() as patch:
        patch.setattr(
            pipeline, "_evaluation_models", lambda *_: pipeline.get_models(["naive"])
        )
        with pytest.raises(ValueError, match="Actual model roster"):
            run(listing(next_rows))
    assert pointer.read_bytes() == previous
    assert dashboard_data.load_forecast_data()[1]["run_id"] == first_run

    original_copy = rehearsal.shutil.copyfile

    def incomplete_copy(source, target):
        if source.name == "weekly.csv":
            raise OSError("interrupted artifact copy")
        return original_copy(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(rehearsal.shutil, "copyfile", incomplete_copy)
        with pytest.raises(OSError, match="interrupted artifact copy"):
            run(listing(next_rows))
    assert pointer.read_bytes() == previous
    assert {path.name for path in (artifacts / "snapshots").iterdir()} == {first_run}

    def interrupt(path, value):
        if path == pointer:
            raise KeyboardInterrupt("stopped before selecting the new snapshot")
        atomic_json(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(rehearsal, "atomic_json", interrupt)
        with pytest.raises(KeyboardInterrupt):
            run(listing(next_rows))
    assert pointer.read_bytes() == previous
    ledger = Ledger(state / "ledger.sqlite3", state / "results", clock=clock)
    issued = ledger.inspect()
    assert [entry["status"] for entry in issued["issues"]] == ["replay", "replay"]
    assert all(len(entry["forecasts"]) == 24 for entry in issued["issues"])
    assert ledger.inspect(prospective=True) == []

    def no_rescore(*args, **kwargs):
        pytest.fail("A completed retry must reuse the archived run")

    with monkeypatch.context() as patch:
        patch.setattr(pipeline, "_evaluate", no_rescore)
        second = run(listing(next_rows))
    second_run = second["run_id"]
    assert second["status"] == "selected" and second_run != first_run
    assert second["added_rows"] == 0
    assert ledger.inspect() == issued
    with pytest.raises(ValueError, match="replay cannot provide"):
        ledger.settle(second_run)
    assert (artifacts / "snapshots" / first_run / "weekly.csv").exists()
    assert dashboard_data.load_forecast_data()[1]["run_id"] == second_run
    assert dashboard_data.load_quality_data()[2]["run_id"] == second_run
    states = [
        json.loads(path.read_text()) for path in (state / "attempts").glob("*.json")
    ]
    assert sorted(record["status"] for record in states) == [
        "failed",
        "failed",
        "failed",
        "failed",
        "interrupted",
        "selected",
        "selected",
        "unchanged",
        "unchanged",
    ]
    trials = pd.read_csv(state / "results/trials.csv")
    assert len(trials) == 4 and not trials.duplicated(["run_id", "model"]).any()

    # A reader pins the first complete edition even if selection switches mid-read.
    newest_pointer = pointer.read_bytes()
    pointer.write_bytes(previous)
    original_file = dashboard_data._snapshot_file

    def switch(path, meta):
        if path.name == "weekly.csv":
            atomic_json(pointer, json.loads(newest_pointer))
        return original_file(path, meta)

    with monkeypatch.context() as patch:
        patch.setattr(dashboard_data, "_snapshot_file", switch)
        weekly, bundle, _, _ = dashboard_data.load_forecast_data()
        assert (str(weekly.index[-1].date()), bundle["run_id"]) == (
            "2026-12-13",
            first_run,
        )
    assert dashboard_data.load_forecast_data()[1]["run_id"] == second_run

    # Include a historical live issue and its outcome in the private checkpoint.
    separate = Clock()
    separate.now = "2026-11-02T09:00:00+05:30"
    live = Ledger(ledger.path, ledger.results, clock=separate)
    origin, target = "2026-11-01", "2026-11-08"
    archive(live.results, "original-live", [(origin, 100, False)], separate.now)
    live.issue(origin, "original-live")
    separate.now = "2026-11-09T09:00:00+05:30"
    archive(
        live.results,
        "first-vintage",
        [(origin, 100, False), (target, 110, False)],
        separate.now,
    )
    live.settle("first-vintage")
    original_records = live.inspect()
    assert len(live.inspect(prospective=True)) == 3
    # Overlapping raw batches in the checkpoint are restored only once.
    shutil.copyfile(batch, store / "duplicate.parquet")
    restored = tmp_path / "empty-runner" / "private"
    restored.mkdir(parents=True)
    rehearsal.restore(state, restored)
    monkeypatch.setenv("CARDAMOM_SNAPSHOT_DIR", str(restored / "artifacts"))
    assert dashboard_data.load_forecast_data()[1]["run_id"] == second_run
    cold_store = read_store(restored / "raw/store")
    assert len(cold_store) == len(set(row_keys(cold_store))) == 5
    assert set(row_keys(cold_store)) == set(row_keys(read_store(store)))
    recovered = Ledger(restored / "ledger.sqlite3", restored / "results", clock=clock)
    assert recovered.inspect() == original_records
    assert recovered.inspect(prospective=True) == live.inspect(prospective=True)
    result = rehearsal.refresh(
        restored, config.RAW_FILE, MODELS, lambda _: listing(next_rows), clock=clock
    )
    assert (result["status"], result["added_rows"], result["run_id"]) == (
        "unchanged",
        0,
        second_run,
    )
    assert recovered.inspect() == original_records
    rehearsal.restore(state, restored)
    assert recovered.inspect() == original_records
    revised_rows = [next_rows[0], auctions("19-Dec-2026"), *next_rows[1:]]
    revised = rehearsal.refresh(
        restored, config.RAW_FILE, MODELS, lambda _: listing(revised_rows), clock=clock
    )
    assert (revised["status"], revised["added_rows"]) == ("selected", 1)
    assert revised["run_id"] != second_run
    assert recovered.inspect() == original_records
    assert digest(config.RAW_FILE) == original_seed


def test_incomplete_scan_and_writer_contention(tmp_path, feeds):
    clock = Clock()
    state = tmp_path / "private"
    with rehearsal._writer(state):
        with pytest.raises(ValueError, match="Another refresh writer"):
            rehearsal.refresh(state, config.RAW_FILE, MODELS, lambda _: "", clock=clock)
    with pytest.raises(IngestionError, match="Page cap"):
        rehearsal.refresh(
            state,
            config.RAW_FILE,
            MODELS,
            lambda _: listing(feeds[:2], truncated=True),
            clock=clock,
            max_pages=1,
        )
    assert not (state / "raw/store").exists()
    assert not (state / "artifacts/current.json").exists()
    assert (
        json.loads(next((state / "attempts").glob("*.json")).read_text())["status"]
        == "failed"
    )


def test_stale_cutoff_keeps_valid_raw_rows(tmp_path, feeds):
    clock = Clock()
    clock.now = "2026-12-21T00:00:00+05:30"
    with pytest.raises(
        ValueError, match="Stale auction data through 2026-12-15; expected 2026-12-20"
    ):
        rehearsal.refresh(
            tmp_path, config.RAW_FILE, MODELS, lambda _: listing(feeds), clock=clock
        )
    assert len(read_store(tmp_path / "raw/store")) == 3
    assert not (tmp_path / "artifacts/current.json").exists()


@pytest.mark.parametrize(
    ("file", "error"),
    [
        ("forecast_page.json", "invalid coverage counts"),
        ("data_quality.csv", "Data-quality summary contradicts"),
    ],
)
def test_semantic_validation_blocks_hash_consistent_corruption(
    tmp_path, feeds, monkeypatch, file, error
):
    original = pipeline._score_and_stage

    def corrupt(raw_path, models, plan, manifest, stage, *args):
        outputs, reported, hashes = original(
            raw_path, models, plan, manifest, stage, *args
        )
        altered = stage / file
        if file == "forecast_page.json":
            bundle = json.loads(altered.read_text())
            bundle["comparison"][0]["scored_n_since_2020"] = None
            atomic_json(altered, bundle)
        else:
            altered.write_text(
                altered.read_text().replace(
                    "summary,last_complete_week,2026-12-13,",
                    "summary,last_complete_week,2026-12-06,",
                )
            )
        hashes[file] = digest(altered)
        meta = json.loads((stage / "meta.json").read_text())
        atomic_json(stage / "meta.json", {**meta, "files": hashes})
        return outputs, reported, hashes

    monkeypatch.setattr(pipeline, "_score_and_stage", corrupt)
    with pytest.raises(ValueError, match=error):
        rehearsal.refresh(
            tmp_path, config.RAW_FILE, MODELS, lambda _: listing(feeds), clock=Clock()
        )
    assert not (tmp_path / "artifacts/current.json").exists()
    assert not (tmp_path / "ledger.sqlite3").exists()
