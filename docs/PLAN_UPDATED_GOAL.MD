# Cardamom prediction after P7

**Decision review · 18 December 2026** | [Original plan](PLAN.md) · [Next prompts](CODEX_PROMPTS_UPDATED.MD)

**Stay with the prediction goal. Change the next steps.** The dashboard and the walk-forward comparison follow the original plan. We can produce a forecast today, but we have yet to show that any model improves on carrying forward the latest weekly price under the agreed rules. The largest risk of drifting away from prediction is going straight from one feature experiment to automated distribution.

## What the evidence supports

Use [the M6 split-calibration run](../results/metrics/aa65facb701b4403b149887aa70d721b.csv) through **13 December 2026**. It contains 264 rows across 11 models, 12 horizons and two windows. Its [forecast bundle](../artifacts/forecast_page.json) agrees with [the gate](../src/cardamom/eval/gate.py) on all 132 statuses. Excluding the reference, **0 of 120 challenger–horizon pairs pass**.

- Only ETS improved point error in both windows, at 7, 8, 9, 10 and 12 weeks. Every gain there was below 0.001% of naive MAE. No challenger had positive skill with a two-sided DM p-value below 0.05 in even one window.
- [The earlier model report](MODEL_REPORT.md) recorded ETS passes at 7, 8, 10 and 12 weeks using earlier coverage estimates. P7 froze calibration before each test window. Recent coverage at those four horizons is now 94.7%, 92.1%, 94.6% and 94.6%. All exceed 85%. The earlier comparison remains historical evidence only.
- **Band quality is a separate problem.** The naive 80% band covered 86.8–97.4% of recent outcomes across horizons. None fell within 75–85%. In the longer window coverage fell as low as 58.97% at 12 weeks. A blanket narrowing would make some misses worse.
- [The trial log](../results/trials.csv) has 45 rows across 12 runs and 21 distinct recorded pairs of model and canonical configuration JSON, including naive. These are neither independent replications nor a complete count of method choices. For example, the new run omits Chronos parameters recorded earlier and the interval method lacks a dedicated version field.

### What carrying forward the price costs

These are historical naive errors and coverage. Each cell gives **recent_3y / since_2020**. MAPE measures percentage error in price. Promotion uses absolute log-change error.

| Weeks | Scored forecasts | Calibration errors | Price MAPE | Nominal 80% band coverage |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 39 / 86 | 38 / 18 | 2.69% / 3.60% | 92.31% / 80.23% |
| 4 | 39 / 83 | 37 / 17 | 6.35% / 8.72% | 89.74% / 85.54% |
| 8 | 38 / 80 | 36 / 16 | 9.78% / 12.48% | 92.11% / 80.00% |
| 12 | 37 / 78 | 35 / 15 | 11.74% / 14.20% | 94.59% / 58.97% |

At four weeks the snapshot shows ₹2,668.41/kg carried forward to 10 January 2027, with a historical range of ₹2,392.08–3,050.59. The displayed 37.8% up estimate comes from 14 of 37 residual scenarios. That fraction alone cannot justify a directional call.

## Review of the remaining work

| Original item | Finding | Recommended disposition |
| --- | --- | --- |
| P6b · M5 | [The registry](../src/cardamom/models/registry.py) has no LightGBM. [GBM](../src/cardamom/models/ml.py) uses scikit-learn. There are no LightGBM trial rows. | Close the missing point and quantile comparison with a bounded experiment. Keep it off the critical path to testing new information. |
| P7 · M6 | The forecast page and gate work. The held-out calibration objective remains open. | Show realized coverage, investigate calibration separately and preserve the current reference run. |
| R1 and R2 | The old sequence makes both reviews optional. | Run both before adding inputs. Repeat after feature changes and before interpreting any win. |
| P8 · M7 | A two-column file loses publication and revision history. “Best model” can pick a model that ignores features. Better than a weak parent can still lose to naive. | Use point-in-time inputs, a frozen feature-aware parent, paired comparisons and separate feature and promotion decisions. |
| P9 · M8 | Scheduling and alerts provide no new evidence of skill. The raw store is gitignored. A fresh runner needs persistent state. | Start preserving forecasts early. Prove replay, freshness and recovery before enabling delivery. |
| R3 and appendix | The prototype notes about unrun Chronos, absent tests and missing significance checks are stale. | Sync docs with identified runs. Preserve the baseline and original plan. |
| M9 | No remaining implementation prompt establishes a decision user or operating costs. | Defer simulator, regime models, commentary and API until a specific user need is established. |

## What counts as a better prediction

**Question.** At the last complete Sunday, what will the small-cardamom market's weekly volume-weighted price be in 1–12 weeks, how uncertain is it, and does the estimate improve on today's price? The target remains the market index in ₹/kg. Individual lots, grades and sell/hold returns are outside this target.

**Proposed focus.** Use four weeks as the first research question because it represents a roughly monthly planning cycle. The end user, decision costs and smallest useful error reduction are still unknown. Confirm those before the next experiment or record four weeks as a provisional planning assumption. A change of focus after seeing results starts a new experiment. Report all 12 horizons and keep the existing per-horizon gate regardless of focus.

| Decision | Evidence required | Consequence |
| --- | --- | --- |
| Did a feature add information? | Same model with and without that group, identical scored cases. Positive change in skill in both windows at the predeclared horizon. | Retain for research only. A small gain can still leave the model below naive. |
| May a point forecast lead? | Apply [PLAN §6](PLAN.md#6-evaluation-protocol-and-the-promotion-gate) through the unchanged gate at each horizon. | Rank PASS rows by recent skill, then longer-window skill, then model name. Otherwise show naive plus a historical risk band and “no demonstrated edge”. |
| Are the bands reliable? | Show both empirical coverages, sample sizes and pinball losses at 0.1, 0.5 and 0.9. Identify any miss of the nominal range. | Keep the fallback visible with its observed limitations. Missing bounds are unavailable. Never infer point skill from interval quality. |
| Can we claim useful direction or savings? | Directional accuracy versus the base rate, call count and binomial p-value, plus prospective evidence for the intended decision and a user-defined material benefit. | Until supported, describe P(up) as a historical estimate. Avoid trading, cost-saving or probability-calibration claims. |

**Fixed comparison.** Predict cumulative log change from the last observed price. Naive predicts zero. Skill is `1 − MAE_model / MAE_naive` on paired log changes. Use expanding histories, the configured 150-week minimum, four-week origin spacing, `recent_3y` (156 weeks) and `since_2020` (from 1 January 2020). Keep existing MAE, MAPE, MASE, direction, pinball, coverage and corrected Diebold–Mariano (DM) reporting.

**Fixed gate.** Require positive skill and 75–85% inclusive coverage of the nominal 80% band in **each** window, using unrounded values. Consistent positive skill across both satisfies the alternative to a favorable significant DM test. Report favorable DM separately (positive skill and two-sided p < 0.05). Missing required evidence cannot pass. Naive is the reference. No new significance threshold, economic hurdle or extra evaluation window is introduced. Any change to the rules needs explicit approval.

## Protect the comparison first

1. **Reconcile evidence (A1–A2).** Identify a run by ID, input cutoff, code version, models, settings, feature and calibration versions, input hashes and timestamp. Store the originating parameters of each candidate, including external data vintages. Log one trial per model/configuration evaluated, including losses. Separate deterministic replays and failures from new configurations. The [default pipeline](../src/cardamom/pipeline.py) evaluates seven models, while the M6 comparison includes eleven. A default refresh can silently shrink the roster. The current [metadata](../artifacts/meta.json) names only five models and an older generation time. Matching cutoffs alone cannot establish that files belong together.
2. **Trace information at each origin (A1 and T1).** Rebuild from truncated raw records around both COVID gaps and the last incomplete week. [Weekly interpolation](../src/cardamom/data/weekly.py) uses a later observation to close interior gaps. [The harness](../src/cardamom/eval/backtest.py) skips imputed origins and targets, so verify the effect before concluding there is leakage. Check training labels, fit-time transforms, auctioneer membership and publication dates. Inject future price, quantity, membership and revision changes. Earlier eligible predictions must remain identical. Resolve confirmed leakage before comparing candidates.
3. **Separate development from reporting (A2).** Freeze the question, comparator, transformations, missing-data policy, hyperparameters, trial budget and stopping rule in a dated manifest before scoring. Use only targets realized before 2020 for development, in expanding time order. The old pre-2023 cutoff overlaps the longer test. If early data are too sparse, keep fixed defaults or defer. Never optimize against either reporting window. Both have been inspected and overlap in calendar time. A new historical winner is exploratory evidence. Only forecasts saved before new outcomes can provide fresh confirmation.
4. **Keep the uncertainty visible (B1).** Fit residual quantiles per model and horizon using only targets strictly earlier than that window's first origin. M6 calibration ends on 2019-12-29 and 2023-12-10 for the longer and recent windows, respectively. There are just 15–18 and 34–38 errors per horizon. The four-week step leaves overlapping errors at longer horizons. Check the interpretation of DM lag units, the directional test and Wilson ranges under dependence. Do not treat the two windows, multiple horizons or repeated trials as independent votes.
5. **Check what the user sees (B1).** [Forecast selection](../src/cardamom/analytics/forecast.py) currently chooses the endpoint winner for the whole path. If a future winner passes only at week 8, earlier points must not imply promotion at weeks 1–7. Test mixed statuses, unavailable bounds and stale bundles. [Interval code](../src/cardamom/eval/intervals.py) serves a point under the field name `price_med` while scored q50 adds a residual median. Distinguish the model point, the predictive median and P(up) in reports. A nominal band must carry its measured coverage.

A failed integrity check blocks affected comparisons and publication. Save the failing case, isolate the fix, rerun the unchanged protocol under a new ID and show the impact. Keep prior runs and the legacy seed reproduction intact.

## A finite prediction experiment

Start saving as-issued forecasts as soon as run identity is reliable (S1). Run the research below without waiting for new observations. Treat B2 and L1 as separate comparisons so a change of band method or estimator cannot be mistaken for a feature gain.

| Task | Single question and proposed budget | Decision |
| --- | --- | --- |
| B2 · calibration | Does one volatility-scaled residual method improve the naive band? One challenger against the frozen split method, same points. | Report both methods at all horizons. Identify where coverage reaches 75–85% in both windows and whether tail pinball losses improve. Keep exploratory results separate from the serving configuration. |
| E1 · auction data | Does arrival pressure add information beyond the existing sold-volume feature? One added feature group using existing data. | Compare fixed Ridge with and without the group and with naive. This can proceed without an external file. |
| E2–E3 · external data | Does one available driver improve the same fixed Ridge parent? At most two additional groups in this round, one at a time, no combinations or lag sweep. | Use the exact same eligibility and scoring procedure as E1. Record a reason for every deferred group. |
| L1 · P6b | What does the missing LightGBM comparison show on unchanged inputs? One fixed point configuration and one fixed quantile configuration. | Compare with naive and existing GBM. Separate native quantiles from the standard P7 comparison. No extra trees, seeds or settings in response to results. |
| D1 · decision | Did any frozen candidate improve on naive under the full gate? | Publish a table of gains, failures, denominators and uncertainty. If none passes, stop this round and continue recording naive and the frozen research forecasts. |

### How to run the comparisons

**Band experiment.** Predeclare one scale, for example the trailing 13-week standard deviation of weekly log returns available at each origin. Use only adjacent observed weeks. When the scale is missing or zero, use the unscaled reference band and flag the fallback. Divide eligible calibration errors by their origin scale, freeze their quantiles before each test window, then multiply by the test origin scale. Apply a predeclared minimum sample rule and report excluded errors. Changing future volatility must leave earlier bands unchanged. This experiment cannot improve the point forecast by construction. Avoid selecting the prettiest band per horizon after looking at the results.

**Feature experiment.** The existing [feature builder](../src/cardamom/features/build.py) already includes trailing sold volume and week-of-year terms. A proposed first addition is the log ratio of trailing four-week to 26-week mean arrivals, with missing or nonpositive denominators handled explicitly. Use the existing standardized Ridge with alpha 30 as a fixed, interpretable parent that accepts features. Test that the extra column actually reaches the estimator. Keep any data-dependent transformation inside each training history. Track the existing small-sample fallback to zero log change separately.

**External inputs.** There is currently no `data/external/` directory. Start with the first eligible sources in the priority order below. The candidate definitions are hypotheses to freeze before testing. They do not assume data access or causal effects.

| Priority | Hypothesis and candidate feature | Evidence needed before use |
| --- | --- | --- |
| 1 · Idukki/Kerala rainfall | A four-week rainfall total lagged 13 weeks may precede a supply change. | Station or grid, units, aggregation boundaries, release schedule and historical vintages. |
| 2 · USD/INR | A trailing four-week log change in the last published rate may track export demand. | Quote convention, market close, holidays, time zone and first availability. |
| 3 · festival calendar | A known upcoming festival in the next four weeks may shift demand relative to ordinary seasonality. | A calendar available at issuance, with no hindsight substitution of later confirmed dates. |
| 4 · exports/imports | The latest released change in monthly volume may add demand information. | Accurate release dates, units and revisions. An observation month alone is insufficient. |

For each release keep series ID, observation period, value, availability timestamp, vintage, source and units. For each historical feature row use only releases known by its cutoff, including the vintage available then. Define staleness and missingness before scoring. A two-column source needs independent evidence of a conservative publication lag and lack of revisions. No future backfills. Unverifiable availability or inadequate history means **defer**, with the missing evidence recorded. Use local files only unless retrieval is authorized.

**Paired ablation.** For each group, join naive, parent and augmented predictions on window, origin, target week and horizon. Verify identical outcomes, calibration eligibility and training rows for the incremental comparison. Publish the full eligible count, matched count, excluded cases and fallback rate. Compute `Δskill = skill_augmented − skill_parent` on common cases. Keep for research only if both deltas are positive at the declared focus, drop if either is nonpositive, defer if the comparison is invalid. A restricted subset cannot replace the official full-window gate. A publishable candidate must cover the standard evaluation cases with its frozen missing-input policy.

**Stop rule.** When the declared comparisons finish, close the experiment. Archive failures as well as wins. A new pass warrants checking its magnitude, concentration in a few episodes, overlap and performance on later issued forecasts. A miss warrants a new research round only for genuinely new information, an identified defect or a specific new user decision. Never keep searching on the same outcomes to turn a FAIL into a PASS.

## Record future predictions before automating delivery

**S1 · Issue and settle.** Preserve the first forecast issued for each completed week, including naive and every frozen candidate under review. Record issue time, cutoff, target week, horizon, run ID, configuration, model, point, band, P(up), status and which model was displayed. Protect the original record on retries. Settle separately against the first available complete observed target, preserving its data version. Mark pending, missing, late and imputed cases explicitly. Historical replays are useful for tests but cannot supply evidence of real-time performance. Never recreate a missed forecast after seeing its target.

**D1 · Revisit on a schedule.** Propose a quarterly review of matured, on-time pairs using existing metrics with counts and exclusions. A short calendar period may yield very few long-horizon outcomes. Treat insufficient evidence as unresolved. Report prospective performance separately from the two official windows. Track failed and missing issues, actual coverage and changes in direction or magnitude. Investigate any deterioration, label stale forecasts, and distinguish an operational rollback from a change to the promotion rule. Do not retune from weekly fluctuations.

**O1 · Rehearse a refresh.** Run daily ingest and weekly forecast locally in dry-run mode with fixtures first. Choose durable private storage for the ignored Parquet batches and forecast records, independently of the published dashboard snapshot. Publish only a complete, validated set under one run ID. Restore the last good snapshot on failure, display its age and suppress stale alerts. Test on a fresh runner with an empty checkout, interrupted writes and repeated jobs.

**O2 · Preview alerts and the digest.** The digest can report observed market moves and naive ranges even if nobody passes. Generate it from the same selected artifacts as the dashboard. Start with observed price and volatility alerts only. Prove duplicate suppression and simulate failure notifications locally.

**O3 · Verify operations.** Agree the host, storage, time zone, release cutoff, model roster, notification destination and source permissions. Obtain authorization for external delivery and deployment. Test failure notifications, then document **14 consecutive unattended days**, including two weekly cycles, before calling M8 complete. A working schedule says nothing about forecast accuracy.

## Milestone decisions

| Checkpoint | Evidence to review | If blocked |
| --- | --- | --- |
| Before experiments | A1 audit, T1 leakage checks and A2 frozen run manifest | Resolve leakage or missing run identity. Continue offline fixture work. |
| First week of collection | B1 honest presentation and S1 immutable issue record | Mark a missed issue. Preserve old snapshots. |
| End of M7 round | B2, E1, eligible E2–E3, L1 and D1 decision report | Record unavailable data or dependencies as deferred, with no implied win. |
| Before release | D1, O1–O3 and R3 agree on run, gate, fallback and observed operations | Keep delivery disabled or roll back to the last verified snapshot. |
| After release | Quarterly D1 with newly matured pairs | If no credible edge emerges, keep the descriptive dashboard and labeled naive outlook. Reopen M9 only for a documented use case. |

**Verification for this review.** The seven-model default pipeline run used isolated output directories. It produced 584 weeks, 10,087 backtest rows and 168 metric rows, with no challenger passing. The weekly CSV matches the working processed file byte for byte. The [seed baseline](baseline/weekly.csv) differs in numeric serialization, with maximum absolute difference below 1e-9. The eleven-model findings above come from the stored M6 run. No new candidates were fitted or entered into the project trial log.

## Revision scorecard

These scores evaluate the **two planning documents**. Model promotion remains at **0/120**. Each column scores 0 for absent, 1 for partial and 2 for verified against the stated requirement. Completion requires 2 in every column. The scores are a review rubric for this task.

| Criterion | What earns 2 |
| --- | --- |
| A · Evidence | Current run, trial count, coverage and earlier ETS discrepancy reconcile to local files. |
| B · Goal | Target, comparator, horizons, success criteria and fallback preserve §6. |
| C · Integrity | Timing, leakage, overlapping windows, repeated selection and calibration have explicit controls. |
| D · Research | Finite comparisons, data prerequisites, keep/drop/defer decisions and stopping rules are specified. |
| E · Delivery | As-issued evidence, recovery, alert safety and M8 completion have observable checks. |
| F · Execution | Remaining work maps to individual prompts with dependencies and acceptance tests. References resolve. |

Each row describes the revised version after one change. Scores carried forward unchanged where no criterion moved. No score regressed.

| Round and revision | A | B | C | D | E | F | Biggest remaining bottleneck |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | --- |
| 1 · Reconciled P7 evidence and remaining prompts | 2 | 1 | 1 | 1 | 1 | 0 | No separate decisions for features and headline forecasts. |
| 2 · Defined prediction success | 2 | 2 | 1 | 1 | 1 | 0 | Both historic windows have already influenced what we know. |
| 3 · Specified controls for valid comparisons | 2 | 2 | 2 | 1 | 1 | 0 | P8 still lacked a finite set of tests. |
| 4 · Bounded the experiment | 2 | 2 | 2 | 2 | 1 | 0 | No trustworthy record of forecasts issued before outcomes. |
| 5 · Defined issue, settlement and release checks | 2 | 2 | 2 | 2 | 2 | 0 | The plan still needed executable tasks. |
| 6 · Wrote prediction and evaluation prompts | 2 | 2 | 2 | 2 | 2 | 1 | No operational rehearsal prompts. |
| 7 · Split P9 into offline and authorized stages | 2 | 2 | 2 | 2 | 2 | 1 | A read-only review could not deliver R1 regression tests. |
| 8 · Assigned leakage tests to T1 | 2 | 2 | 2 | 2 | 2 | 1 | The traceability check found O2 only inside a task range. |
| 9 · Mapped O2 explicitly and rechecked | 2 | 2 | 2 | 2 | 2 | 2 | All document checks pass. Fresh prediction evidence remains the project bottleneck. |

Final checks covered 15 prompt blocks, 21 local link targets, the four naive comparison rows, trial counts and all 132 model–horizon records in the saved forecast comparison.
