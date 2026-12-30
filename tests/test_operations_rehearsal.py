import json
import subprocess
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

from cardamom import config
from cardamom.eval.manifest import digest
from cardamom.ingest.store import read_store, row_keys
from cardamom.ledger import Ledger


def test_fresh_worker_uses_restored_snapshot_and_suppresses_stale_digest(
    tmp_path, monkeypatch
):
    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    for number, page in enumerate(
        sorted((Path(__file__).parent / "fixtures").glob("*_[12].html")), 1
    ):
        (fixtures / f"page-{number}.html").write_bytes(page.read_bytes())

    seed = config.RAW_FILE
    seed_hash = digest(seed)
    now = "2026-12-15T11:00:00+05:30"
    original = tmp_path / "original"
    fresh_worker = tmp_path / "empty-worker"
    fresh_worker.mkdir()
    restored = fresh_worker / "restored"

    def cli(module, *args, cwd=tmp_path):
        return subprocess.run(
            [sys.executable, "-m", f"cardamom.{module}", *map(str, args)],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    refresh_args = (
        "--seed",
        seed,
        "--fixtures",
        fixtures,
        "--now",
        now,
        "--models",
        "naive",
        "momentum",
    )
    initial = cli("refresh", "--state", original, *refresh_args)
    assert initial.returncode == 0, initial.stderr
    selected = json.loads(initial.stdout)
    run_id = selected["run_id"]
    cutoff = selected["expected_cutoff"]
    assert (selected["status"], cutoff, selected["added_rows"]) == (
        "selected",
        "2026-12-13",
        3,
    )

    retry = cli(
        "refresh",
        "--state",
        restored,
        "--restore-from",
        original,
        *refresh_args,
        cwd=fresh_worker,
    )
    assert retry.returncode == 0, retry.stderr
    result = json.loads(retry.stdout)
    assert (result["status"], result["run_id"], result["added_rows"]) == (
        "unchanged",
        run_id,
        0,
    )
    assert (restored / "artifacts/current.json").read_bytes() == (
        original / "artifacts/current.json"
    ).read_bytes()
    rows = list(row_keys(read_store(restored / "raw/store")))
    assert len(rows) == len(set(rows)) == 3
    assert set(rows) == set(row_keys(read_store(original / "raw/store")))
    ledger = Ledger(restored / "ledger.sqlite3", restored / "results")
    prior_ledger = Ledger(original / "ledger.sqlite3", original / "results")
    assert ledger.inspect() == prior_ledger.inspect()
    (issue,) = ledger.inspect()["issues"]
    assert issue["status"] == "replay" and len(issue["forecasts"]) == 24
    assert ledger.inspect(prospective=True) == []

    monkeypatch.setenv("CARDAMOM_SNAPSHOT_DIR", str(restored / "artifacts"))
    app = AppTest.from_file(str(config.ROOT / "app/pages/forecast.py")).run()
    assert not app.exception
    assert {f"Run {run_id}", f"Data through {cutoff}"} <= {
        caption.value for caption in app.sidebar.caption
    }
    preview = cli("digest", "--state", restored, "--now", now, cwd=fresh_worker)
    assert preview.returncode == 0, preview.stderr
    assert f"**Cutoff** {cutoff} · **Run** `{run_id}`" in preview.stdout
    markers = restored / "market-alert-previews"
    before = set(markers.glob("*"))
    stale = cli(
        "digest",
        "--state",
        restored,
        "--now",
        "2026-12-22T11:00:00+05:30",
        cwd=fresh_worker,
    )
    assert stale.returncode == 1 and stale.stdout == ""
    assert stale.stderr.strip() == (
        "[DRY RUN] Weekly digest failed. Market alerts suppressed. "
        "Expected closed week 2026-12-20, found 2026-12-13"
    )
    assert set(markers.glob("*")) == before
    assert digest(seed) == seed_hash
    print(
        f"Fixture only: cutoff={cutoff}; run_id={run_id}; restored_rows={len(rows)}; "
        f"retry_added_rows={result['added_rows']}; replay_forecasts={len(issue['forecasts'])}; "
        f"dashboard_and_digest=matched; stale_exit={stale.returncode}; stale_stdout_bytes=0"
    )
    print(stale.stderr.strip())
