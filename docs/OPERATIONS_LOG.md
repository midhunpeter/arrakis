# Cardamom operations log

## 2026-12-30 · O3 pending

The harness records D1, O1 and O2 as approved. D1 stopped the research round and retained the naive forecast with its historical risk band for weeks 1–12. Agreement on the operating settings, verification of source access rules and authorization for activation, deployment and delivery are pending. The Actions draft is disabled. [D1 review](PREDICTION_REVIEW.md) · [Runbook](OPERATIONS_RUNBOOK.md)

## Offline recovery evidence · 2026-12-30

- The fixture ingest added 3 rows and added 0 on retry. A new worker process with an empty working directory restored 3 unique raw rows and the original 24 replay forecast records. It added 0 rows on refresh retry and preserved the selected edition.
- Streamlit AppTest and the local digest agreed on cutoff `2026-12-13` and fixture run ID `d5df6adffb74107aafb6ee77e5d4db16c13a207a2ac727e3cc44ef7567af4909`.
- At a clock expecting cutoff `2026-12-20`, the digest exited `1`, produced 0 bytes of digest output and preserved the preview markers. The simulated failure reached stderr.
- The draft's daily and weekly test commands reported `11 passed in 0.53s` and `6 passed in 11.82s`, respectively.

## Live evidence

Observation has not started. There are no live job IDs, verified deployment or recovery IDs, or delivery receipts in the saved evidence. M8 remains pending until 14 consecutive unattended days, two weekly cycles and zero manual repairs are recorded.

| Scheduled and actual time (UTC) | Job and GitHub run/attempt ID | Expected and observed cutoff | Checkpoint and selected dashboard run ID | Delivery ID and time | Outcome or recovery evidence |
| --- | --- | --- | --- | --- | --- |
| Pending | — | — | — | — | Awaiting authorized operations |
