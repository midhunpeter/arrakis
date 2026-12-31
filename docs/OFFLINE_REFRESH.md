# Offline refresh rehearsal

Use the locked environment and a disposable private state directory. Place the saved archive responses in page order as `page-1.html`, `page-2.html`, and so on. Supply the full frozen roster for the state. The two models below are a small fixture roster for exercising the refresh and recovery paths.

```sh
rehearsal_dir=$(mktemp -d)
mkdir "$rehearsal_dir/fixtures"
cp 'tests/fixtures/Archive - Daily Auction Price of Small Cardamom _ Spices Board_1.html' "$rehearsal_dir/fixtures/page-1.html"
cp 'tests/fixtures/Archive - Daily Auction Price of Small Cardamom _ Spices Board_2.html' "$rehearsal_dir/fixtures/page-2.html"
UV_OFFLINE=1 uv run --locked --extra dashboard --extra model-bakeoff python -m cardamom.refresh \
  --state "$rehearsal_dir/private" --fixtures "$rehearsal_dir/fixtures" \
  --now 2026-12-15T11:00:00+05:30 --models naive momentum
```

Repeat the command to check idempotence. Add `--restore-from "$rehearsal_dir/private"` and point `--state` at a separate empty directory to rehearse a cold restore. The seed must match the checkpoint. Restore consolidates overlapping raw records and copies the ledger using SQLite’s backup API. The checkpoint carries the previous selection, archived runs and attempt history. Retrying that restore reuses the destination it initialized. Use one authoritative state and one refresh writer per rehearsal.

For local dashboard inspection, set `CARDAMOM_SNAPSHOT_DIR` to the absolute path of `private/artifacts` and start the usual Streamlit command. `current.json` selects a single immutable edition. Each dashboard read pins the edition it opened. Previous editions remain available for recovery. See `private/attempts/` for fixture hashes, cutoff, rows added, run ID and failures. A retry marks a lingering running attempt as interrupted. The fixture forecasts in `private/ledger.sqlite3` are S1 replays. They cannot issue live forecasts or settle prospective outcomes.

The cutoff is the most recent Sunday that has closed in Asia/Kolkata. A scan must reconcile pagination through the stored overlap and show that the archive reaches that cutoff. Auctions in an open week are saved privately. The next valid edition uses closed-week rows, the official backtest settings and the same gate. A stale source, parser failure or invalid candidate leaves the last complete edition selected. The fixture scan establishes continuity of the captured pages. Detecting an auction the source omitted requires independent source evidence.

## Inspect and exercise the ledger

Use a separate SQLite file to replay the fixture issue and inspect the ledger. These commands
read the archived `naive` and `momentum` forecasts under `private/results/`. `inspect` exports
the ledger as JSON. `inspect --prospective` returns an empty array because replays are excluded
from prospective scoring.

```sh
fixture_run=$(uv run --locked --offline --extra dashboard --extra model-bakeoff python -c \
  'import json, sys; from pathlib import Path; print(json.loads(Path(sys.argv[1]).read_text())["run_id"])' \
  "$rehearsal_dir/private/artifacts/current.json")
ledger_local() {
  uv run --locked --offline --extra dashboard --extra model-bakeoff python -m cardamom.ledger \
    --db "$rehearsal_dir/ledger-demo.sqlite3" --results "$rehearsal_dir/private/results" "$@"
}
ledger_local issue --origin 2026-12-13 --run-id "$fixture_run" --replay
ledger_local inspect
ledger_local inspect --prospective
```

For an eligible live issue, the ledger expects a completed official `scheduled_refresh`
snapshot for that Sunday before the exclusive Tuesday noon deadline in Asia/Kolkata.
Pass reviewed, completed research runs with `--research-run-id` on a live issue. Use
`ledger_local settle --run-id <run_id>` with later data vintages in availability order to
preserve the first eligible observed outcome. Passing the fixture run ID to `settle` exits
with status 2 and reports `A replay cannot provide prospective outcomes`. Live integration
remains pending. [Ledger CLI](../src/cardamom/ledger.py) ·
[D1 prospective evidence](PREDICTION_REVIEW.md#prospective-matched-results)

## Weekly digest and alert previews

After the fixture refresh, point the digest at the same dashboard selection:

```sh
CARDAMOM_SNAPSHOT_DIR="$rehearsal_dir/private/artifacts" UV_OFFLINE=1 \
  uv run --locked --extra dashboard --extra model-bakeoff python -m cardamom.digest \
  --state "$rehearsal_dir/private" --now 2026-12-15T11:00:00+05:30 --horizon 4
```

The default forecast horizon is four weeks. The Markdown digest goes to stdout, and new alert previews go to stderr. The same command with `--now 2026-12-22T11:00:00+05:30` simulates a stale-snapshot failure on stderr and exits with status 1. With no `--now`, the command uses the current time. The preview checks the latest closed Sunday in Asia/Kolkata and requires a completed run generated between that week's close and preview time. Mixed or missing artifacts, an imputed cutoff, or missing latest supply block the preview. Missing bounds or coverage at the selected horizon allow a digest with unavailable fields and suppress all market alerts. Observed coverage outside the promotion range is reported alongside the historical range.

| Rule | Eligibility and threshold |
| --- | --- |
| Weekly move | Compare two adjacent observed Sunday prices. The absolute simple return must exceed 8%, up or down. Exactly ±8% is excluded, allowing for floating-point round-off. |
| High price crossing | Require at least 52 observed prices strictly before the current week. The preceding calendar week must be observed and at or below the prior 90th percentile. The current price must be strictly above that same threshold. A downward crossing or a price that stays above the threshold produces no alert. |
| High volatility | Require 13 adjacent observed weekly log returns (14 observed prices) and at least 52 valid prior rolling estimates. Alert when the current sample standard deviation exceeds the prior 80th percentile. Equality produces no alert. |

Percentiles use linear interpolation over eligible history before the current week. Imputed or missing weeks break adjacency and are omitted from percentile samples. The digest's 1-, 4-, 13- and 52-week price changes use observed prices at exact calendar endpoints. An unavailable endpoint makes that change unavailable.

The cooldown is one preview per rule per weekly cutoff, including retries and revised run IDs. Each cutoff can trigger anew. Keep `market-alert-previews/` under the private rehearsal state to retain deduplication across invocations. The atomic markers record local preview claims before printing and stay separate from any ledger. An interruption after a claim can suppress that preview on retry. The command performs no network requests or delivery.

## Publication and private storage proposal

| Option | Operational trade-off |
| --- | --- |
| Git data branch | A commit can carry a complete edition, and a reader pinned to its commit SHA can reproduce it. Frequent binary and CSV updates increase repository history and checkout cost. Publication also needs a writer that can update the branch ref. |
| Versioned release artifact | Each approved run can be a single immutable bundle with a manifest and file hashes. A reader can verify the whole download before selecting it. Rollback selects an earlier verified version. The host needs artifact retention and a way to retrieve and atomically select a version. |

The proposal uses versioned release artifacts for the reviewed dashboard bundle and an access-controlled, encrypted, versioned object store for raw batches, the S1 database and private run and attempt history. It calls for consistent SQLite backups, immutable Parquet batches, a checksummed checkpoint manifest, and a conditional pointer update after verification. Retain previous versions for restore and use a single writer or fenced lease across scheduled runners. The rehearsal uses a local filesystem lock and atomic rename and covers process interruption. The production storage backend, host-loss durability, credentials and retention policy require separate verification. Deployment and delivery remain pending. [Operations runbook](OPERATIONS_RUNBOOK.md)
