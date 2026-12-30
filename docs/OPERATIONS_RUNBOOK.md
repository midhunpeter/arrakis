# Cardamom operations runbook

## Release prerequisites

The harness approved D1, O1 and O2. D1 closed the research round and retained naive plus a historical risk band at all 12 horizons. The operational model roster requires its own agreement. The existing manifest uses Asia/Kolkata and a deadline 36 hours after the Sunday close, exclusive (Tuesday at 12:00 local). The saved production reference covers 11 models. The default pipeline covers seven. Freeze the approved roster, exact configurations and offline assets, and require the same roster during refresh and recovery. [D1 decision](PREDICTION_REVIEW.md) · [O1 and O2 rehearsal](OFFLINE_REFRESH.md)

| Confirm before activation | Current evidence |
| --- | --- |
| Actions runner and dashboard host | Pending. The draft uses a proposed disposable runner label for fixture rehearsals. |
| Private checkpoint store and publication target | Pending. O1 proposes a versioned, access-controlled object store for private state and immutable release artifacts for the dashboard. |
| Operating timezone, deadlines, schedules and model roster | Pending agreement. The existing issue policy and production reference are recorded above. |
| Operations owner, recipient and channel | Pending. Record who receives job failures and missing-run alerts, and who receives the digest. |
| Source access rules | Pending verification. The saved archive pages and export establish parser inputs. They supply no approval for automated retrieval or redistribution. |
| Activation, deployment and external delivery | Each requires explicit authorization with the agreed targets and scope. |

Before approving the source connection, record a dated copy or reference to the Spices Board's applicable robots rules and terms or written permission. Check the exact crawler identity, archive path and paginated query, acceptable request rate and publication rights. Confirm the fetcher's page cap, delay, retry and redirect behavior fit those rules. If rules are absent, unclear or prohibit the operation, keep the corresponding operation deferred until the source owner resolves it. [Archive fetch implementation](../src/cardamom/ingest/fetch.py)

## Disabled Actions draft

The draft sits outside `.github/workflows/` and each job has a literal false guard. It defines fixture checks with existing test entry points. The proposed rehearsal runner label represents a disposable runner with Python 3.12, uv and the locked dependencies provisioned for offline use. Job checkout uses a read-only repository token, with credential persistence disabled. The jobs share one concurrency group and preserve the running job. Timeouts bound both jobs. Check the run history for delayed, skipped or superseded jobs, including runs replaced in the pending concurrency slot. [Workflow draft](../.github/workflow-drafts/cardamom-operations.yml)

| Job | Proposed GitHub cron (UTC) | Asia/Kolkata time |
| --- | --- | --- |
| Daily ingest | `17 4 * * *` | Daily at 09:47 |
| Weekly refresh | `47 4 * * 2` | Tuesday at 10:17 |

## Production sequence after approval

1. Start on a fresh runner. Acquire a shared writer lease for both jobs and use a conditional update on the private checkpoint pointer so a delayed or superseded runner cannot replace a newer checkpoint. Scope credentials to their jobs. Ingest needs source access and the private checkpoint location. Give publication and notification access only to the operations that use those targets. Keep raw batches, SQLite files, private attempts and delivery receipts in private storage.
2. Restore the exact checkpoint version to an empty workspace. Verify its manifest, hashes and seed identity. The private checkpoint must carry incremental Parquet batches, a consistent SQLite backup of the forecast and settlement ledger, prior runs and attempts, the current edition, and delivery receipts. Resume from the last confirmed checkpoint on retry. Daily ingest validates the complete source overlap, appends deduplicated Parquet and verifies a new private checkpoint before advancing its pointer.
3. Weekly refresh validates a current source scan and the latest closed, observed Sunday before selecting a complete snapshot with the frozen roster. Use the existing refresh validation and evaluation gate. Preserve the first valid live issue before the deadline, handle late or missing issues according to S1, and settle eligible observed outcomes separately. The current fixture command records replays. A live S1 integration requires its own verification before use. Persist verified private state before switching the public selection.
4. Publish the validated dashboard edition as one version, preserving the previous verified edition. At the approved deployment, load the dashboard and compare its displayed run ID, cutoff and forecast to the selected pointer. Check the metadata hash and all edition file hashes against the manifest. Record the host and deployed edition version in the operations log.
5. Render the digest from the same selected edition only after the source and deployment checks succeed. Evaluate freshness at delivery time through the existing digest guard. A failed source scan, stale cutoff, mixed edition or failed deployment blocks market delivery. Keep incident notifications independent of the digest. Use one durable delivery key per channel and cutoff for the digest and one per channel, cutoff and rule for market alerts. On an ambiguous acknowledgement, reconcile with the provider using that key before retrying. Record the provider receipt and timestamp when delivery is confirmed. Dry-run preview markers serve the fixture tests.

## Monitoring and recovery

- Check both scheduled job completions and the newest source date against the expected cutoff. Set an independent deadline monitor on the approved host or monitoring service for missing runs, platform outages, stale data and weekly deadline breaches. Each incident record needs the job URL if available, expected and observed cutoff, checkpoint version, selected run ID, error and recovery status. Use a bounded retry for transient failures within the agreed issue deadline. Deduplicate failure notifications by incident and verify the recipient received the message with a provider delivery ID.
- Before activation, run the fixture checks in the draft. On an authorized production-like test, interrupt a write and recover with a fresh runner that has no prior workspace. Compare raw row identities, first forecasts and settlements, delivery receipts, the selected run ID and edition hashes before and after recovery. Verify one controlled failure arrives at the authorized destination. Record local rehearsal and live recovery evidence separately.
- On a failed write, preserve the previous verified checkpoint and dashboard selection. Hold the affected job, release or expire its writer lease, and retain the failure record. Restore the last verified checkpoint to an empty workspace, check the seed, manifest, batches and ledger, and retry from that version using the original logical issue and delivery keys.
- To roll back a bad deployment, pause scheduling and outgoing delivery, then atomically select the previous verified edition by its run ID and metadata hash. Verify the dashboard shows that edition and its cutoff. Retain the latest valid private checkpoint and as-issued history. If private state is also corrupt, restore the prior checkpoint and reconcile later issues and receipts from verified retained records before resuming. Keep expired forecasts and issues visible through their existing history and apply freshness checks before delivery resumes.

## Acceptance

Keep M8 pending until the live log contains verified cold recovery, a confirmed failure delivery, stale-digest suppression and a dashboard deployment matched to its selected edition. Then record 14 consecutive unattended days including two weekly cycles, with no manual repairs. Log the dated daily and weekly job IDs, cutoffs, selected run IDs, checkpoint versions, receipts and exceptions. Start a new observation window after a missed cycle or manual repair. Fixture or manually triggered acceptance drills provide rehearsal or recovery evidence only. [Operations log](OPERATIONS_LOG.md)
