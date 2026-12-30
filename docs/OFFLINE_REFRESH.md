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

## Publication and private storage proposal

| Option | Operational trade-off |
| --- | --- |
| Git data branch | A commit can carry a complete edition, and a reader pinned to its commit SHA can reproduce it. Frequent binary and CSV updates increase repository history and checkout cost. Publication also needs a writer that can update the branch ref. |
| Versioned release artifact | Each approved run can be a single immutable bundle with a manifest and file hashes. A reader can verify the whole download before selecting it. Rollback selects an earlier verified version. The host needs artifact retention and a way to retrieve and atomically select a version. |

Use versioned release artifacts for the reviewed dashboard bundle. Keep raw batches, the S1 database and private run and attempt history in an access-controlled, encrypted, versioned object store. Back up SQLite consistently to a new object and store it with immutable Parquet batches and a checksummed checkpoint manifest. Update the private checkpoint pointer conditionally only after verifying the new checkpoint, and keep previous versions for restore. A scheduler would need a single writer or a fenced lease across runners. The rehearsal uses a local filesystem lock and atomic rename and covers process interruption. The production storage backend, host-loss durability, credentials and retention policy require separate verification.
