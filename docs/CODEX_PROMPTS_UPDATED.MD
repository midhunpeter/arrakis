# Codex prompts after P7

Use these in place of the remaining [original prompts](CODEX_PROMPTS.md). Start with **A1**. Each block is one task. The [updated plan](PLAN_UPDATED_GOAL.MD) explains the evidence and decisions. The [original evaluation protocol](PLAN.md#6-evaluation-protocol-and-the-promotion-gate) remains authoritative.

## Run order

1. **A1 → T1 → A2** replaces optional R1/R2 with an integrity review, leakage tests and a reproducible experiment record. Fix any confirmed blocker in its own task before relying on affected results.
2. **B1 → S1** makes the existing outlook clear and starts preserving real forecasts now. Do not wait for a winning model.
3. **B2** tests one interval hypothesis. **E1 → E2 → E3** replaces P8. E1 needs no external files. Repeat E2 and E3 once per eligible group within the declared budget. If no files qualify, document the deferral and continue.
4. **L1** closes the P6b gap independently. **D1** reviews all evidence. Repeat A1 and T1 for changed paths before D1.
5. **O1 → O2 → O3** replaces P9. **R3** updates user instructions. Repeat D1 when new outcomes mature. M9 stays outside this sequence.

## Standing instructions for each block

Each prompt refers back to these rules. Read `AGENTS.md`, `docs/PLAN.md` §6 and `docs/PLAN_UPDATED_GOAL.MD` first. Work in `src/cardamom/`. Use uv and the existing locked environment. Keep the seed immutable and use offline fixtures. No downloading, live requests, deployment, commits, pushes or external sends without explicit authorization.

- Use the existing `predict_path`, `eval/backtest.py`, `eval/metrics.py`, split calibration and `eval/gate.py`. Preserve both windows, the official origin grid, 1–12 weeks, metrics, legacy behavior and gate. Request approval before any change to these. No alternative scoring harness.
- For experiments, freeze inputs and settings first. Use only pre-2020 realized targets for any selection. Score both windows once per frozen configuration. Log every evaluated configuration once per run in `results/trials.csv` with metrics under `results/metrics/<run_id>.csv`. Include naive, preserve failures and describe repeated runs. Keep research outputs separate from published artifacts.
- For code changes, include focused tests and future-mutation tests for each feature/model. Run `uv run --locked --extra dashboard --extra model-bakeoff pytest -q`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .` and the default pipeline. Use temporary output directories for verification so checks leave official trials and published files unchanged. Check seed parity to 1e-9 after refactors. Report skips, timings, outputs, remaining risks and the diff summary. For read-only reviews use saved evidence only.
- If a prerequisite is missing, name it, mark the affected branch deferred and complete independent checks. No substitute inputs, silent model omissions, or claims of passing without evidence.

## A1 · Audit the forecast before extending it

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Read-only review, no reruns.
Reconcile results/metrics/aa65facb701b4403b149887aa70d721b.csv with results/trials.csv,
artifacts/forecast_page.json, meta.json, the standalone CSVs, docs/MODEL_REPORT.md and
the actual registry. Explain any differing calibration methods, rosters and statuses.
Trace what each feature, fit, interval, metric and UI selection knows at issue time.
Check gap interpolation, partial weeks, availability of auctioneers, imputed targets,
four-week origin spacing vs DM lags, overlapping windows, repeated selection and P(up).
Return a severity-ranked table with file and line, evidence, impact, test and proposed fix.
Acceptance: reproduce the saved 264 metric rows and 0/120 challenger passes by inspection
or explain any discrepancy. Distinguish proven defects from risks. Identify release blockers.
```

## T1 · Prove forecasts respect the information cutoff

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Add focused regression tests from
the A1 audit. Rebuild weekly histories from truncated auction fixtures before and after a gap
and across the final-week boundary. Compare only common complete, observed origins on a fixed
grid. Mutate future prices, quantities and auctioneer membership independently. Verify unchanged
earlier feature rows at eligible origins, fitted predictions, quantiles and calibration cutoffs.
Test that an imputed origin or target cannot be scored and a future training label cannot enter
the fit. Exercise optional adapters with mocks when unavailable. No network or weight downloads.
Acceptance: demonstrate sensitivity to an intentional look-ahead in a test double. Include a
coverage matrix for the actual registry. Report any gaps, isolate a real failing case for a
separate fix and block affected comparisons. Never weaken a test to accommodate leakage.
```

## A2 · Freeze a reproducible evaluation

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Implement one versioned run
manifest shared by pipeline.py and eval/results.py. Keep previous runs readable and unchanged.
Record code revision and dirty state, input hashes, as-of time, roster, exact parameters,
feature and calibration versions, windows, step, target, trial budget, missingness policy
and decision rule. Include the run ID in generated artifacts and validate the expected roster.
Write the planned comparison before scoring. Distinguish scheduled refreshes, new candidates,
failed runs and deterministic replays. Do not promote incomplete or mixed runs.
Use four weeks as provisional research focus unless the user supplies another decision horizon.
Keep all 12 reported horizons. Record the two windows as already inspected.
Acceptance: tests catch same-date mixed runs, an omitted optional model, configuration changes,
duplicate logging on retry and a changed input hash. Demonstrate a reproducible isolated replay.
```

## B1 · Make the forecast and its limits agree

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Update the forecast bundle and
Forecast page to show nominal coverage, observed coverage in both windows, calibration and
scored counts, and a warning for observations outside 75–85%. Keep naive plus the historical
risk range and the exact no-demonstrated-edge badge when no challenger passes.
Select each plotted horizon under its own gate. Identify model changes along the path.
Distinguish the model point, residual-adjusted q50 and approximate P(up) uncertainty.
Check run ID, weekly cutoff and required fields. No fitting or reading results/ in the app.
Acceptance: AppTest plus synthetic tests for only week 8 passing, zero passes, missing bounds,
stale same-cutoff artifacts and missing naive. Show the four-week output for the M6 snapshot
where available. Do not change scoring, the gate or the residual method.
```

## S1 · Preserve predictions as issued

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Add a local append-only forecast
ledger and a separate outcome settlement record. Record naive, displayed and frozen research
forecasts, including origin, issue timestamp, target, horizon, model/config, run ID, data version,
point, quantiles, P(up), gate and chosen headline. Define the weekly issue deadline in the manifest.
Protect the first valid issue against retries or conflicting reruns. Settle only complete,
observed targets available after issue. Record late, missing, pending, imputed and replay cases
separately. Never backfill a live prediction. Keep dashboard access through exported artifacts.
Acceptance: a fake clock proves no early settlement, repeated issues and settlements are idempotent,
a later data revision cannot rewrite history, and replays never enter prospective scores.
Provide offline commands for issuing, settling and inspecting records. Do not enable a schedule.
```

## B2 · Test one calibration hypothesis

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Use A2 to freeze one research-only
volatility-scaled residual band for naive versus the original split band. Use the trailing 13
weekly returns at each origin, with adjacent observed endpoints only. Predeclare minimum counts,
zero-scale and missing-data fallback before scoring. Fit scaled residual quantiles separately by
horizon using only calibration targets strictly earlier than the first test origin in each window.
Rescale at issuance. Keep points unchanged. Never select settings from test coverage.
Write results/calibration_comparison.csv with run references, both methods, h, window, counts,
fallbacks, coverage and all three pinball losses. Explain any trade-off and show all failures.
Acceptance: test strict cutoff equality, future volatility mutation, missing history, a flat series
and identical point predictions. Report where both coverages qualify and whether tail losses improve.
Keep production, gate and P(up) unchanged. Stop after this comparison.
```

## E1 · Run the first paired feature experiment

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Freeze one arrivals feature in A2,
the log ratio of trailing 4-week and 26-week mean qty_arrived. Use completed observed weeks,
declare valid counts, handle zero and missing values causally and flag fallback predictions.
Compare naive, existing Ridge(alpha=30) and the same Ridge plus this feature. Keep sold-volume
and all old features fixed. Use the existing model interface and evaluation pipeline.
Build a reusable group comparison around the harness. Match training cases and scored keys
(window, origin, target_week, h) across arms. Check identical actuals. Report full and paired
counts, exclusions and fallback frequency. Never promote from a restricted subset.
Write results/ablation.csv keyed by run, group, h and window with skill, delta vs parent,
DM vs naive, pinball, coverage, gate and reason. Preserve previous groups on later runs.
Acceptance: test future mutation, gaps, real feature delivery to the estimator, a known paired
delta and improvement over parent while still losing to naive. Keep for research only if both
focus-horizon deltas are positive. Otherwise drop or defer invalid comparisons. Stop after one group.
```

## E2 · Establish one external series as it was known at the time

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Inspect local data/external/ and
its source notes. Choose the next eligible group in the updated plan's fixed priority order.
If none qualifies, list the missing files or release evidence, mark deferred and stop this branch.
Implement only that loader under src/cardamom/exog/ with a Sunday-indexed as-of interface.
Document units, geography, publication timezone and lag, revisions, vintage, provenance, missing
values and staleness. Use the value released by each historical row's cutoff. Never backfill.
Require historical vintages for revised data. Accept date,value only with documented conservative
lag and nonrevision evidence. Calendar inputs must have been knowable at issuance.
Acceptance: small fixtures prove correct behavior for a late release, exact cutoff, subsequent
revision, missing week and stale observation. Mutating later releases cannot change earlier rows.
Show the earliest usable training and calibration dates. No model evaluation in this task.
```

## E3 · Decide whether one external driver adds information

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Use one verified E2 loader and
freeze one feature definition from docs/PLAN_UPDATED_GOAL.MD in A2. Run E1's paired comparison
against the original Ridge and naive. Do not stack earlier groups, scan lags or vary the parent.
Show availability at every origin, paired counts, data lost, fallback rates and training coverage.
If the history cannot support both windows and their prior calibration, defer and explain.
Acceptance: modifying later releases leaves earlier model forecasts unchanged. Append the
per-window and per-horizon rows to results/ablation.csv. Give a keep/drop/defer decision with
both focus-horizon deltas and a separate official gate outcome. Stop after this group. Across
this round allow at most two external groups. Record deferred sources with reasons.
```

## L1 · Finish the missing P6b comparison

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Check the registry and trial log
first. If the LightGBM comparison already exists, report its run IDs and stop. Otherwise use
the existing model-bakeoff extra locally. Register a direct LightGBM point model and a 0.1,
0.5, 0.9 quantile variant using the original features only. Freeze one configuration each
with a deterministic seed, no tuning. Treat the three quantiles as one forecast configuration.
Use predict_path for cumulative log change and the median for the quantile model. Keep native
quantile diagnostics labeled separately from the P7 split bands used for gate comparisons.
Acceptance: test shape, crossing handling, determinism, missing optional dependency and future
mutation. Report paired scores against naive and existing gbm on both windows, log the trials
and explain failures. Do not replace the published roster or run a follow-up search.
```

## D1 · Make the prediction decision

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Use saved results and settled
records only. Write docs/PREDICTION_REVIEW.md with the cutoff, run IDs, configuration counts,
comparison methods, evidence gaps, retained and deferred groups, plus a model × horizon table
for both windows. Include naive, sample sizes, skill, MAPE, MASE, DM p-values, pinball, coverage,
direction with base rate and binomial p-value. Use eval/gate.py on full-precision official
metrics. List PASS horizons, reasons for failures and the selected headline at each horizon.
Compare with the frozen M6 reference. Discuss tiny gains, dependence and repeated comparisons.
Report prospective matched results separately using existing metrics on on-time, matured,
observed outcomes. Show pending and excluded counts. If none have matured, say so.
Acceptance: reconcile rows to trials and the selected artifact. Mark differences between research
and production. State plainly if nothing passes. Close the round with a continue, defer or stop
decision, without altering the gate, tuning settings or treating retrospective wins as fresh proof.
```

## O1 · Rehearse a recoverable refresh

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Build an offline refresh command
around the existing daily ingest and weekly pipeline. Use fixture responses, a fake clock and
temporary storage. Restore and deduplicate raw batches plus S1 records on a clean runner.
Validate source completeness, Sunday cutoff, staleness, run manifest, model roster, coverage
fields and data quality before atomically selecting one complete dashboard snapshot.
Preserve the previous snapshot and record failures. Ensure one writer and idempotent retries.
Acceptance: simulate no change, new auctions, partial week, failed parser, missing model,
interrupted write and restart from empty checkout. Verify no lost records, duplicated forecasts
or mixed artifact sets. Compare a data branch with versioned release artifacts for publication
and propose durable private storage for raw data and ledgers. Do not deploy or publish.
```

## O2 · Generate alerts and a digest locally

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Add dry-run rules for a weekly move
above 8%, crossing the prior 90th price percentile and 13-week volatility above its prior 80th
percentile. Document crossing direction, history minimums, equality, cooldown and gaps. Use
observed data only and exclude the current observation from historical thresholds.
Generate an artifact-only Markdown digest with price, changes, supply, horizon, selected forecast,
historical range, coverage caveat, status badge, cutoff and run ID. Reuse dashboard selection.
No LLM, network or actual sends. Suppress market alerts on stale or incomplete inputs.
Acceptance: frozen tests cover each trigger and non-trigger, short history, imputation, retry
deduplication, missing band, mixed runs, no passing model and a passing horizon. Print one digest
and one simulated failure notification. Keep dry runs separate from the delivery ledger.
```

## O3 · Enable approved operations and verify M8

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Require successful O1 and O2,
a D1 decision and an agreed host, private state store, publication target, timezone, issue
deadline, model roster, recipient and channel. Verify source access rules before automation.
Prepare disabled GitHub Actions for daily ingest and weekly refresh, with explicit schedule,
least privilege, concurrency control, recovery, monitoring and a rollback runbook. Validate
offline first. Obtain explicit authorization before activating, deploying or sending anything.
Prove a fresh runner can restore state. Check a failure reaches the authorized channel and
stale data cannot trigger a digest. Verify dashboard deployment against the selected snapshot.
Acceptance: record dated job IDs, cutoffs, delivery IDs and recovery evidence in an operations
log. Require 14 consecutive unattended days including two weekly cycles and no manual repairs.
Report pending until real evidence exists. A simulation cannot complete the observation period.
```

## R3 · Synchronize the documentation

```text
Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions. Compare README.md, AGENTS.md,
docs/PLAN.md, docs/MODEL_REPORT.md, the updated plan and the latest D1 review with actual
commands, dependencies, artifact formats and operating state. Update active instructions and
link historical findings to their original runs. Keep the original plan, prompts, historic
results and baseline intact. Mark proposals, deferred sources and pending deployment explicitly.
Acceptance: verify links, documented offline commands and which model roster each command runs.
Explain the old ETS outcome versus held-out calibration and identify the current headline source.
Report any unresolved contradictions. Change documentation only.
```
