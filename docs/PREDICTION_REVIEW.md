# Prediction review

**Decision on 2026-12-30 — Stop this research round.** No challenger passes at any horizon.
The saved production forecast selects **naive plus a historical risk band** at weeks 1–12, with the
label **“no demonstrated edge.”** Retain arrivals for research only under its frozen four-week rule.
Continue preserving on-time naive and frozen research forecasts as eligible issues become available.
Fresh evidence will come from settled forecasts issued before their outcomes.

## Cutoff and run inventory

The last complete observed week was **Sunday, 2026-12-13**. The saved weekly index contains 584
weeks, and the point forecast targets its Sunday-ending volume-weighted price in ₹/kg. The
provisional research focus is four weeks. The official evaluation still reports weeks 1–12 in
`recent_3y` and `since_2020`. [Weekly index](../data/processed/weekly.csv) · [Evaluation protocol](PLAN.md#6-evaluation-protocol-and-the-promotion-gate) · [Updated plan](PLAN_UPDATED_GOAL.MD)

The trial ledger has **59 rows across 18 run IDs**, reconciling to **1,200 metric rows** in 18 files.
There are **34 distinct recorded model/configuration pairs**, including 27 challenger pairs
and 12 pairs with repeat entries. Distinct means model name plus canonicalized recorded config JSON.
That count includes naive controls, different phases, and repeated fits. Modern config JSON includes
run context, and some older records omit parameters, so it is a count of logged identities.
The M6-era ledger had 45 rows, 12 runs and 21 such pairs. The six later scored runs add 14 trial
rows, including the two LightGBM selection runs. [Trial ledger](../results/trials.csv) · [M6-era inventory](PLAN_UPDATED_GOAL.MD#what-the-evidence-supports)

| Evidence | Run ID | Trials | Metric rows and role |
| --- | --- | ---: | --- |
| M6 frozen production reference | [aa65facb701b4403b149887aa70d721b](../results/metrics/aa65facb701b4403b149887aa70d721b.csv) | 11 | 264 official, including naive and 10 challengers |
| B2 original split band | [3e3484d685b04bb491918dc591e24794-original_split](../results/metrics/3e3484d685b04bb491918dc591e24794-original_split.csv) | 1 | 24 naive control rows |
| B2 volatility-scaled band | [3e3484d685b04bb491918dc591e24794-volatility_scaled](../results/metrics/3e3484d685b04bb491918dc591e24794-volatility_scaled.csv) | 1 | 24 research-only naive band rows |
| E1 arrivals | [678b0aee714843e7aef62fa5c1e43dc6](../results/metrics/678b0aee714843e7aef62fa5c1e43dc6.csv) | 3 | 72 official-window rows for naive, Ridge and Ridge with arrivals |
| E2/E3 external groups | [e3-external-deferred-2026-12-30](../results/runs/e3-external-deferred-2026-12-30/deferral.md) | 0 | 24 ineligible ablation rows with no external metrics |
| LightGBM pre-2020 selection, chosen settings | [eaeb243b120e4dd085f24e3dd198c332](../results/metrics/eaeb243b120e4dd085f24e3dd198c332.csv) | 3 | 36 selection rows for naive and two variants |
| LightGBM pre-2020 selection, alternate settings | [61012a6b02a44d26be653d048a6d70c0](../results/metrics/61012a6b02a44d26be653d048a6d70c0.csv) | 3 | 36 selection rows for naive and two variants |
| LightGBM report (L1) | [b286ac1eb25a45119b18188454f20b6d](../results/metrics/b286ac1eb25a45119b18188454f20b6d.csv) | 3 | 72 official split-band rows for naive and two variants, plus 24 native interval rows |
| Earlier seven-model run | [1fc8ed277029447b80469eb69e02877a](../results/metrics/1fc8ed277029447b80469eb69e02877a.csv) | 7 | 168 historical two-window rows |
| Earlier ten-model run | [fbc897b11f3743a5b59cb71bda4cb89e](../results/metrics/fbc897b11f3743a5b59cb71bda4cb89e.csv) | 10 | 240 historical two-window rows |
| Earlier Chronos run | [56b3076a4ab947e1b6cdc66ff939d490](../results/metrics/56b3076a4ab947e1b6cdc66ff939d490.csv) | 1 | 48 historical two-window rows, including an unlogged naive control |
| Eight earlier 2019 selection runs | See below | 16 | 192 historical selection rows |
| Failed scheduled refresh | [141e0198a8c541f7990d633705462034](../results/runs/141e0198a8c541f7990d633705462034/manifest.json) | 0 | 0 metrics. Roster check blocked the seven-model default from replacing the 11-model bundle. |

The eight earlier selection run IDs are `3ecb1ca367ac4a73bd1e084a88cab0ff`,
`21431ccf8dee4ad4b4fdea062a699355`, `b86ddb07e63a4369b0363bb2a834ddb6`,
`546982f46aba44a989a918507eff9d42`, `88ad25dad47448e38145d4bde2712723`,
`b9adbd5df7124ddd961564f353791382`, `5c31041937cc465cbef272dadafa5a38`, and
`95174131f41a477e967cce9ae9042251`. Each has an archived metrics file and two trial rows,
one for the candidate and one for naive. The earlier seven-model, ten-model and Chronos runs
reproduce the M6 point metrics for their overlapping rows. They use the same historical outcomes.
[Trial ledger](../results/trials.csv) · [Earlier model report](MODEL_REPORT.md)

## Comparison and gate

- The official walk-forward design expands the history, requires 150 weeks of training history and
  steps through origins every four weeks. The recent window spans 156 weeks and the longer
  window starts on 2020-01-01. Scoring excludes imputed origins and targets. The comparator
  carries forward the origin price, giving zero predicted cumulative log change.
  [Backtest](../src/cardamom/eval/backtest.py) · [Configuration](../src/cardamom/config.py)
- Skill is `1 − MASE`, where MASE is model log-change MAE divided by naive MAE on matched
  cases. MAPE is in price units as a percentage. Each split band adds the pre-window residual
  q10, q50 and q90 to the predicted log change. The first eligible test origins are
  2023-12-17 and 2020-01-05. The last calibration targets are 2023-12-10 and 2019-12-29,
  respectively. Per horizon there are 37–39 and 78–86 scored cases and 34–38 and 15–18
  original calibration errors, respectively. [Metrics](../src/cardamom/eval/metrics.py) ·
  [Split calibration](../src/cardamom/eval/intervals.py) · [E3 grid inventory](../results/runs/e3-external-deferred-2026-12-30/origin_availability.csv)
- The review applied `promotion_gate` separately to M6, E1 and the LightGBM split rows using the
  stored precision. It requires skill above zero and empirical coverage of the nominal 80% band in
  the inclusive 75–85% range in each window. Consistent positive skill satisfies the DM alternative.
  Favorable DM requires positive skill and a two-sided p-value below 0.05 in the same window and
  is reported separately. Naive is the reference. Selection ranks PASS rows by recent skill, longer
  skill and then model name, with naive as the fallback. [Gate](../src/cardamom/eval/gate.py) ·
  [Selection](../src/cardamom/analytics/forecast.py)

**PASS horizons: none.** M6 has **0/120** challenger horizons, E1 **0/24** including its Ridge
parent, and L1 **0/24**. This is **0/156** distinct challenger model–horizon pairs after counting
the identical Ridge rows once. No challenger had favorable DM in either window. The columns below
list the horizons that failed each requirement. Multiple reasons can apply to the same horizon.

| Model | PASS | Skill ≤ 0 · recent | Skill ≤ 0 · since 2020 | Coverage outside range · recent | Coverage outside range · since 2020 |
| --- | --- | --- | --- | --- | --- |
| `arima` | — | 4, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 2, 3, 4, 6, 7, 11, 12 |
| `chronos` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11 | 1, 2, 3, 4, 8, 9 |
| `drift` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12 | 2, 4, 6, 8, 9, 10 |
| `ensemble` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 8, 9, 10, 11, 12 | 3 | 1, 2, 4, 7, 8, 9, 11, 12 |
| `ets` | — | 1, 2, 3, 4, 5, 6, 11 | 1 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 2, 3, 4, 6, 7, 10, 11, 12 |
| `gbm` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 2, 3, 6, 7, 8, 11, 12 | 2, 3, 4, 7, 8, 10, 11, 12 |
| `lgbm` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 8, 9, 10, 11, 12 | 1, 3, 5, 7 | 2, 3, 4, 7, 10, 12 |
| `lgbm_quantile` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12 | 1, 2, 3, 5, 7, 10, 11, 12 | 1, 2, 8, 11, 12 |
| `momentum` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 5, 9 |
| `ridge` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 8, 9, 10, 12 | 1, 2, 3, 9 | 1, 2, 4, 5, 8, 9, 10, 12 |
| `ridge_arrivals` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 8, 9, 10, 12 | 1, 2, 3, 9 | 1, 2, 5, 6, 8, 9, 10, 12 |
| `seasonal_naive` | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | — | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 |
| `theta` | — | 1, 2, 3, 4, 5, 6, 7 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 | 2, 3, 4, 6, 7, 12 |

### Production artifact

The selected forecast bundle carries cutoff 2026-12-13 and generation timestamp 2026-12-18
12:39:59 UTC. It has 132 forecasts and 132 comparison records.
Its roster, cutoffs, timestamp and all 132 statuses, DM flags and gate inputs reconcile to M6
at the bundle’s serialized precision. Running the dashboard selector on the recomputed gate
and on the bundle both give these headlines. All points are **₹2,668.41/kg**, and all bands
are historical risk bands. [Selected forecast bundle](../artifacts/forecast_page.json)

| Weeks | Target Sunday | Headline | Historical risk band (₹/kg) |
| --- | --- | --- | --- |
| 1 | 2026-12-20 | naive | 2,529.89–2,880.93 |
| 2 | 2026-12-27 | naive | 2,453.19–2,882.14 |
| 3 | 2027-01-03 | naive | 2,392.47–3,031.89 |
| 4 | 2027-01-10 | naive | 2,392.08–3,050.59 |
| 5 | 2027-01-17 | naive | 2,296.12–3,296.70 |
| 6 | 2027-01-24 | naive | 2,325.83–3,211.15 |
| 7 | 2027-01-31 | naive | 2,253.88–3,525.95 |
| 8 | 2027-02-07 | naive | 2,203.32–3,532.66 |
| 9 | 2027-02-14 | naive | 2,080.75–3,400.34 |
| 10 | 2027-02-21 | naive | 2,162.53–3,832.60 |
| 11 | 2027-02-28 | naive | 2,117.65–3,717.42 |
| 12 | 2027-03-07 | naive | 2,134.51–3,825.29 |

The legacy bundle names the model point `price_med` and has no separate residual-adjusted q50.
At four weeks the 37 residual scenarios give a P(up) estimate of 37.8% (14/37), with a Wilson
range of 24.1–53.9%. That is a historical scenario fraction. Naive made zero directional calls
in the backtests. Its nominal 80% band covered 86.84–97.44% of recent outcomes and
58.97–85.54% of longer-window outcomes. None of the recent naive coverages are within
75–85%. [Forecast bundle](../artifacts/forecast_page.json) · [M6 metrics](../results/metrics/aa65facb701b4403b149887aa70d721b.csv)

The bundle predates embedded run IDs and file hashes. The separate `meta.json` is dated
2026-12-15 06:52:38 UTC and names five models. The standalone metrics and forecast CSVs
have 60 rows each, and the standalone backtest has 2,280 rows. The saved recent point metrics
agree on the five-model overlap with M6. The standalone files lack the 11-model bundle's
two-window gate evidence, and the shared cutoff alone cannot establish a common publication.
The current reader accepts these legacy files and uses the forecast bundle for headline selection.
The B2, E1 and L1 archives are research evidence. [Metadata](../artifacts/meta.json) ·
[Standalone metrics](../artifacts/metrics.csv) · [Standalone forecast](../artifacts/forecast.csv) ·
[Dashboard reader](../src/cardamom/dashboard_data.py)

## Research decisions against M6

**Frozen M6.** ETS was the only challenger with positive point skill in both windows, at weeks
7, 8, 9, 10 and 12. Its largest gain was **0.000604% of naive log MAE** (eight weeks, longer
window). Recent band coverage at those five horizons was 94.74%, 92.11%, 89.19%, 94.59%
and 94.59%. The longer band also fell below 75% at weeks 7, 10 and 12. The earlier ten-model
run recorded ETS passes at 7, 8, 10 and 12 with earlier walk-forward coverage estimates.
Frozen split calibration changed those decisions while the point scores matched. M6 supersedes
those statuses for the saved production forecast. [Earlier run](../results/metrics/fbc897b11f3743a5b59cb71bda4cb89e.csv) ·
[M6 metrics](../results/metrics/aa65facb701b4403b149887aa70d721b.csv)

**B2 volatility-scaled band — stop this comparison.** Both configurations have identical naive
points. The B2 original split reproduces all 24 M6 naive metric rows across the fields in this
review. The single scaled method uses the trailing 13 returns between adjacent observed weeks,
at least 10 valid returns and at least 10 scaled calibration residuals per window and horizon.
The original band is used when the scale is unavailable or zero, or scaled calibration is
insufficient. There were 48 missing-scale test fallbacks, all in the longer window. The scaled
method reached 75–85% at weeks 1–3 and 6–9 in the recent window. All 12 longer-window
coverages were below 75%. Neither method qualified in both windows at any horizon. Across 24
window–horizon cells, scaling improved q10, q50 and q90 pinball in 8, 17 and 5 cells,
respectively. Both tails improved together only at recent weeks 7 and 8.
[Calibration comparison](../results/calibration_comparison.csv) · [Scaled manifest](../results/runs/3e3484d685b04bb491918dc591e24794-volatility_scaled/manifest.json)

**E1 arrivals — retain for research only.** The fixed Ridge parent uses alpha 30 and its
existing features. The added group is the log ratio of trailing 4- and 26-week mean arrivals.
The saved ablation matches naive, parent and challenger by window, origin, target and
horizon. It records 456 recent and 985 longer-window matched cases across horizons, with
zero exclusions in each arm and zero test fallbacks. Calibration used the parent fallback
for 12/429 recent and 0/198 longer-window cases. The unchanged Ridge and naive rows
reproduce M6 in the reported fields. Four-week coverage cleared the band rule in both windows,
and skill stayed below zero in both. [Ablation](../results/ablation.csv) · [Frozen manifest](../results/runs/678b0aee714843e7aef62fa5c1e43dc6/manifest.json) ·
[Fallback records](../results/runs/678b0aee714843e7aef62fa5c1e43dc6/fallbacks.csv)

| Four-week window | Matched / full | Ridge + arrivals skill | Δskill above Ridge | Band coverage |
| --- | ---: | ---: | ---: | ---: |
| `recent_3y` | 39 / 39 | −10.9094% | +0.00964 percentage points | 84.62% |
| `since_2020` | 83 / 83 | −3.5494% | +0.12902 percentage points | 84.34% |

**E2/E3 external groups — defer.** Zero sources qualified and zero external models were scored.
At four weeks, all 39 recent and 83 longer-window comparator cases were unavailable for external
pairing. The saved external ablation status is `INELIGIBLE`, with no skill delta or evaluated
gate. The availability grid records zero verified feature weeks. [Deferral record](../results/runs/e3-external-deferred-2026-12-30/deferral.md) ·
[Availability grid](../results/runs/e3-external-deferred-2026-12-30/origin_availability.csv)

| Deferred group | Missing prerequisite |
| --- | --- |
| Idukki/Kerala rainfall | Historical station or grid releases, aggregation, publication timing and revision vintages |
| USD/INR | Point-in-time rate history with quote convention, close, holidays, timezone and first availability |
| Festival calendar | Publication-dated archives showing which dates were known at issuance |
| Exports/imports | Timestamped monthly releases with units and revision vintages |

**L1 LightGBM — archive the existing comparison and stop.** Earlier expanding selection used
2019 targets strictly before 2020. It evaluated four challenger settings across point-log-MAE
and quantile-pinball objectives (two settings per variant), then reevaluated each selected
configuration once on the two reporting windows. Both selected 60 trees, 4 leaves and 30 minimum
samples per leaf. This archive predates the L1 instruction to try a single fixed configuration per
variant. D1 used the saved evaluation. The quantile model's point is its crossing-adjusted median
in both diagnostics. The 24 native interval rows carry no gate status and are a second interval
diagnostic for the same configuration. The split-band naive rows reproduce M6.
[Selection record](../results/lightgbm_selection.json) · [Evaluation manifest](../results/runs/b286ac1eb25a45119b18188454f20b6d/manifest.json) ·
[LightGBM report](LIGHTGBM_REPORT.md)

Neither variant beat naive in the recent window. In `since_2020`, point LightGBM improved at
weeks 5–7 and quantile LightGBM at week 7, peaking there at 1.87% and 1.49% skill. Against
the saved M6 sklearn GBM scores, both LightGBM variants show higher aggregate skill at all
recent horizons. At the four-week focus, their advantages over M6 GBM were 11.67 and 14.70
percentage points in the recent window and their deficits were 1.56 and 2.76 points in the longer
window. The L1 archive contains no same-run GBM trial or origin-level paired GBM losses. The
M6 GBM reference is a descriptive cross-run comparison with matching naive metrics and sample sizes.
A paired L1-vs-GBM result remains deferred for lack of a saved matched comparison.
[M6 metrics](../results/metrics/aa65facb701b4403b149887aa70d721b.csv) · [LightGBM metrics](../results/metrics/b286ac1eb25a45119b18188454f20b6d.csv)

## How much weight the results carry

- Four-week spacing leaves overlapping return and error periods at horizons above four weeks.
  The recent dates overlap the longer window, and the grids can have different origins. The
  corrected DM code uses the week horizon in its lag cutoff and small-sample adjustment
  on a series indexed by scored origins. One lag there generally spans four calendar weeks,
  with longer gaps where cases drop out. The binomial p-values and the displayed Wilson range
  are also sensitive to dependence. Keep the existing metrics and interpret their p-values and
  ranges with those limitations. [DM and direction metrics](../src/cardamom/eval/metrics.py) ·
  [Residual intervals](../src/cardamom/eval/intervals.py)
- Both reporting windows have already been inspected. Horizons, related feature arms, and
  repeated controls reuse outcomes. There is no multiplicity adjustment in these diagnostics.
  A small p-value can also reflect worse accuracy because the DM and binomial tests are
  two-sided. Six direction cells exceeded the majority base rate with nominal binomial
  p < 0.05, all in the longer window. There is no user-defined minimum useful benefit.
  The tiny ETS advantage and the narrow arrivals gain over Ridge give no fresh evidence of
  a useful edge. [Trial ledger](../results/trials.csv) ·
  [Updated decision rules](PLAN_UPDATED_GOAL.MD#what-counts-as-a-better-prediction)
- The legacy M6 trial rows lack an input hash, code revision and complete Chronos parameters.
  Its earlier Chronos-only run records the checkpoint, CPU and quantiles. The modern scored
  manifests agree on the auction-source and auctioneer-label hashes. Versioned B2 and E1
  metric hashes reconcile to their saved CSVs. The older standalone backtest cannot supply
  per-origin losses for M6's full roster or for L1. The aggregate archives let this review
  verify the gate and selection. They cannot establish the effect of individual episodes or
  independently verify point-in-time data and fit behavior for the historical runs.
  [Trial ledger](../results/trials.csv) · [Example research manifest](../results/runs/678b0aee714843e7aef62fa5c1e43dc6/manifest.json)

## Prospective matched results

**No on-time, observed outcomes have matured in the available saved issue and settlement
records.** There is no saved live SQLite ledger or settlement export in this checkout. Counts
describe the available records. The number of unrecorded issue opportunities is unknown.
Two target Sundays in the M6 snapshot have elapsed as of this review, and the snapshot
cannot establish an on-time issue or actual outcome for either. The saved S1 rehearsal
classified the seed origin as late, archived 84 replay forecasts and produced an empty
prospective export. Its rehearsal cases are outside the live counts below. [Ledger implementation](../src/cardamom/ledger.py) ·
[Issue deadline](../src/cardamom/eval/manifest.py)

| Available live records | Count |
| --- | ---: |
| On-time issued origins | 0 |
| Matured complete observed settlements | 0 |
| Matched challenger/naive forecast pairs | 0 |
| Pending issue records / pending target records | 0 / 0 |
| Recorded late / missing / conflicting issue exclusions | 0 / 0 / 0 |
| Recorded missing / imputed outcome exclusions | 0 / 0 |
| Live records excluded for missing comparator | 0 |

The on-time rule requires the saved first issue by the exclusive deadline 36 hours after Sunday
close in Asia/Kolkata. Settlement uses the first available complete observed target after issue and
keeps its data version. A prospective metric row requires the candidate and contemporaneous naive
on the same origin, target week and horizon, with the same issued origin price and settled price.
Those prices and the as-issued point and quantiles supply log-change inputs to the same metrics
function for each frozen configuration and horizon. Missing, pending, imputed, late and replay
records cannot supply eligible pairs. With zero eligible pairs all prospective scores are
unavailable. [Ledger](../src/cardamom/ledger.py) · [Metrics](../src/cardamom/eval/metrics.py)

## Model × horizon scores

The tables have 336 rows across 14 point models and two windows. The 264 M6 rows establish
the production reference. E1 adds the 24 distinct arrivals rows, and L1 adds 48 distinct
split-band LightGBM rows. E1’s repeated naive and Ridge rows and L1’s repeated naive rows are
shown once under M6 after field-by-field reconciliation. All other methods are in the interval
diagnostics below.

Scored n is also the naive-paired DM and interval denominator for each row. Cal n is the
number of pre-window calibration errors. Skill is a percentage of naive log MAE, MAPE is a
price percentage, and pinball is in log-change units. Cov. is empirical coverage of the
nominal 80% band. Calls counts nonzero point directions. Hit % is accuracy among calls.
Up % is the realized up-move frequency among all scored cases. Base % is the larger of
the up and down frequencies among calls, which the two-sided binomial test uses. A dash
marks unavailable or undefined values, including naive's direction and DM against itself.
Display rounding is applied after evaluating the gate. [Metrics definitions](../src/cardamom/eval/metrics.py)

### recent_3y

| Model | h | Scored / cal n | Skill % | MAPE % | MASE | DM p | Pinball q10 / q50 / q90 | Cov. % | Calls | Hit % | Up % | Base % | Binom. p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| naive | 1 | 39/38 | 0 | 2.692 | 1 | — | 0.00572438 / 0.0143457 / 0.00798194 | 92.31 | 0 | — | 48.72 | — | — |
| naive | 2 | 39/37 | 0 | 3.923 | 1 | — | 0.00847713 / 0.0198354 / 0.00963636 | 87.18 | 0 | — | 38.46 | — | — |
| naive | 3 | 39/37 | 0 | 4.396 | 1 | — | 0.0109673 / 0.0225168 / 0.0146076 | 97.44 | 0 | — | 48.72 | — | — |
| naive | 4 | 39/37 | 0 | 6.354 | 1 | — | 0.0146842 / 0.0344815 / 0.0171217 | 89.74 | 0 | — | 48.72 | — | — |
| naive | 5 | 38/36 | 0 | 7.191 | 1 | — | 0.0189635 / 0.0396684 / 0.0206901 | 92.11 | 0 | — | 47.37 | — | — |
| naive | 6 | 38/35 | 0 | 7.247 | 1 | — | 0.0166695 / 0.0422918 / 0.0213675 | 86.84 | 0 | — | 47.37 | — | — |
| naive | 7 | 38/35 | 0 | 8.165 | 1 | — | 0.0195241 / 0.0431159 / 0.0274288 | 94.74 | 0 | — | 47.37 | — | — |
| naive | 8 | 38/36 | 0 | 9.784 | 1 | — | 0.0229302 / 0.0557946 / 0.0303289 | 92.11 | 0 | — | 52.63 | — | — |
| naive | 9 | 37/35 | 0 | 10.079 | 1 | — | 0.0291833 / 0.0598092 / 0.0291159 | 89.19 | 0 | — | 59.46 | — | — |
| naive | 10 | 37/34 | 0 | 10.321 | 1 | — | 0.0249126 / 0.0618586 / 0.0348624 | 94.59 | 0 | — | 56.76 | — | — |
| naive | 11 | 37/34 | 0 | 10.468 | 1 | — | 0.0272066 / 0.0618102 / 0.0324748 | 91.89 | 0 | — | 54.05 | — | — |
| naive | 12 | 37/35 | 0 | 11.739 | 1 | — | 0.028641 / 0.0747014 / 0.0341286 | 94.59 | 0 | — | 54.05 | — | — |
| arima | 1 | 39/38 | 1.598179 | 2.654 | 0.98401821 | 0.63199 | 0.00553392 / 0.0138941 / 0.00802072 | 89.74 | 39 | 56.41 | 48.72 | 51.28 | 0.63143 |
| arima | 2 | 39/37 | 1.427532 | 3.879 | 0.98572468 | 0.57325 | 0.00803051 / 0.0189395 / 0.0090218 | 92.31 | 39 | 51.28 | 38.46 | 61.54 | 0.19188 |
| arima | 3 | 39/37 | 2.265345 | 4.309 | 0.97734655 | 0.28393 | 0.0110097 / 0.0217339 / 0.01415 | 97.44 | 39 | 56.41 | 48.72 | 51.28 | 0.63143 |
| arima | 4 | 39/37 | -0.3795533 | 6.394 | 1.0037955 | 0.78316 | 0.0145461 / 0.0344584 / 0.0168975 | 89.74 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| arima | 5 | 38/36 | 0.3500541 | 7.179 | 0.99649946 | 0.77593 | 0.0186081 / 0.0387933 / 0.0201947 | 92.11 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| arima | 6 | 38/35 | 0.09015585 | 7.252 | 0.99909844 | 0.95435 | 0.0165218 / 0.0416558 / 0.0213962 | 86.84 | 38 | 42.11 | 47.37 | 52.63 | 0.19869 |
| arima | 7 | 38/35 | -0.7145101 | 8.240 | 1.0071451 | 0.47626 | 0.0195495 / 0.0435558 / 0.0280488 | 94.74 | 38 | 36.84 | 47.37 | 52.63 | 0.072537 |
| arima | 8 | 38/36 | -0.4964849 | 9.849 | 1.0049648 | 0.5941 | 0.0227627 / 0.0550376 / 0.0305326 | 92.11 | 38 | 42.11 | 52.63 | 52.63 | 0.19869 |
| arima | 9 | 37/35 | -0.8509713 | 10.189 | 1.0085097 | 0.29047 | 0.0290792 / 0.0580465 / 0.0293641 | 91.89 | 37 | 40.54 | 59.46 | 59.46 | 0.028047 |
| arima | 10 | 37/34 | -0.557174 | 10.403 | 1.0055717 | 0.57576 | 0.0248801 / 0.0606832 / 0.0343689 | 91.89 | 37 | 43.24 | 56.76 | 56.76 | 0.1002 |
| arima | 11 | 37/34 | -0.4595453 | 10.532 | 1.0045955 | 0.57133 | 0.0271002 / 0.0626024 / 0.0321516 | 91.89 | 37 | 45.95 | 54.05 | 54.05 | 0.32819 |
| arima | 12 | 37/35 | -0.3838769 | 11.802 | 1.0038388 | 0.63541 | 0.028386 / 0.0754901 / 0.03413 | 91.89 | 37 | 45.95 | 54.05 | 54.05 | 0.32819 |
| chronos | 1 | 39/38 | -23.12254 | 3.407 | 1.2312254 | 0.21495 | 0.00775561 / 0.0154475 / 0.0096814 | 94.87 | 39 | 51.28 | 48.72 | 51.28 | 1 |
| chronos | 2 | 39/37 | -18.95265 | 4.835 | 1.1895265 | 0.15647 | 0.00957114 / 0.0216579 / 0.0116315 | 92.31 | 39 | 41.03 | 38.46 | 61.54 | 0.012508 |
| chronos | 3 | 39/37 | -29.91521 | 5.929 | 1.2991521 | 0.046274 | 0.00995345 / 0.0254816 / 0.0181874 | 94.87 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| chronos | 4 | 39/37 | -15.87406 | 7.646 | 1.1587406 | 0.11087 | 0.0135691 / 0.0332133 / 0.0186439 | 89.74 | 39 | 48.72 | 48.72 | 51.28 | 0.75207 |
| chronos | 5 | 38/36 | -11.68503 | 8.368 | 1.1168503 | 0.2697 | 0.0156395 / 0.0341392 / 0.0254901 | 97.37 | 38 | 50.00 | 47.37 | 52.63 | 0.74861 |
| chronos | 6 | 38/35 | -18.44059 | 8.988 | 1.1844059 | 0.10613 | 0.0150786 / 0.0367197 / 0.0241248 | 86.84 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| chronos | 7 | 38/35 | -14.4948 | 9.853 | 1.144948 | 0.26406 | 0.0169397 / 0.0423848 / 0.0324853 | 94.74 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| chronos | 8 | 38/36 | -11.44463 | 11.530 | 1.1144463 | 0.44306 | 0.0196597 / 0.0551333 / 0.0345695 | 89.47 | 38 | 47.37 | 52.63 | 52.63 | 0.52134 |
| chronos | 9 | 37/35 | -16.40109 | 12.442 | 1.1640109 | 0.31534 | 0.0225759 / 0.0575609 / 0.0343033 | 91.89 | 37 | 56.76 | 59.46 | 59.46 | 0.74049 |
| chronos | 10 | 37/34 | -10.30045 | 12.131 | 1.1030045 | 0.51222 | 0.0217425 / 0.0564268 / 0.0425458 | 94.59 | 37 | 51.35 | 56.76 | 56.76 | 0.51187 |
| chronos | 11 | 37/34 | -19.14711 | 13.350 | 1.1914711 | 0.21639 | 0.0228783 / 0.0589129 / 0.043847 | 94.59 | 37 | 48.65 | 54.05 | 54.05 | 0.51484 |
| chronos | 12 | 37/35 | -13.165 | 14.255 | 1.13165 | 0.34629 | 0.0262964 / 0.0679814 / 0.0448158 | 83.78 | 37 | 48.65 | 54.05 | 54.05 | 0.51484 |
| drift | 1 | 39/38 | -2.273246 | 2.768 | 1.0227325 | 0.58397 | 0.00634332 / 0.0137767 / 0.00799337 | 87.18 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| drift | 2 | 39/37 | -7.495241 | 4.263 | 1.0749524 | 0.2322 | 0.00844961 / 0.0196751 / 0.010192 | 94.87 | 39 | 41.03 | 38.46 | 61.54 | 0.012508 |
| drift | 3 | 39/37 | -13.21302 | 5.056 | 1.1321302 | 0.12732 | 0.0114528 / 0.0244962 / 0.0164137 | 97.44 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| drift | 4 | 39/37 | -12.58014 | 7.303 | 1.1258014 | 0.12941 | 0.015753 / 0.0358436 / 0.0187615 | 89.74 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| drift | 5 | 38/36 | -14.24852 | 8.456 | 1.1424852 | 0.082787 | 0.0206069 / 0.043273 / 0.0211254 | 94.74 | 38 | 44.74 | 47.37 | 52.63 | 0.33566 |
| drift | 6 | 38/35 | -19.07536 | 8.914 | 1.1907536 | 0.040258 | 0.0198235 / 0.042599 / 0.0228628 | 84.21 | 38 | 39.47 | 47.37 | 52.63 | 0.10757 |
| drift | 7 | 38/35 | -19.82646 | 10.197 | 1.1982646 | 0.050644 | 0.0219808 / 0.0498231 / 0.0290388 | 92.11 | 38 | 39.47 | 47.37 | 52.63 | 0.10757 |
| drift | 8 | 38/36 | -18.84968 | 12.181 | 1.1884968 | 0.030812 | 0.028744 / 0.0612518 / 0.0322947 | 92.11 | 38 | 44.74 | 52.63 | 52.63 | 0.33566 |
| drift | 9 | 37/35 | -22.60951 | 13.076 | 1.2260951 | 0.020498 | 0.0297907 / 0.0665299 / 0.0342422 | 89.19 | 37 | 45.95 | 59.46 | 59.46 | 0.097106 |
| drift | 10 | 37/34 | -25.23671 | 13.716 | 1.2523671 | 0.022324 | 0.0292233 / 0.0679155 / 0.0381509 | 86.49 | 37 | 43.24 | 56.76 | 56.76 | 0.1002 |
| drift | 11 | 37/34 | -33.97475 | 15.046 | 1.3397475 | 0.019934 | 0.030321 / 0.0767481 / 0.0374598 | 89.19 | 37 | 40.54 | 54.05 | 54.05 | 0.10228 |
| drift | 12 | 37/35 | -27.8563 | 16.181 | 1.278563 | 0.056159 | 0.034273 / 0.0811458 / 0.0413745 | 89.19 | 37 | 45.95 | 54.05 | 54.05 | 0.32819 |
| ensemble | 1 | 39/38 | -8.226489 | 2.938 | 1.0822649 | 0.37599 | 0.00598724 / 0.0143552 / 0.00809376 | 84.62 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| ensemble | 2 | 39/37 | -18.72796 | 4.745 | 1.1872796 | 0.16738 | 0.00914924 / 0.0200274 / 0.011191 | 84.62 | 39 | 43.59 | 38.46 | 61.54 | 0.030934 |
| ensemble | 3 | 39/37 | -27.30046 | 5.728 | 1.2730046 | 0.053665 | 0.0102807 / 0.0255275 / 0.016924 | 89.74 | 39 | 41.03 | 48.72 | 51.28 | 0.20507 |
| ensemble | 4 | 39/37 | -14.49299 | 7.501 | 1.1449299 | 0.15029 | 0.0143805 / 0.0342736 / 0.0190322 | 76.92 | 39 | 51.28 | 48.72 | 51.28 | 1 |
| ensemble | 5 | 38/36 | -13.72872 | 8.522 | 1.1372872 | 0.17937 | 0.017749 / 0.039949 / 0.022051 | 84.21 | 38 | 52.63 | 47.37 | 52.63 | 1 |
| ensemble | 6 | 38/35 | -29.49598 | 9.886 | 1.2949598 | 0.018608 | 0.018556 / 0.0448099 / 0.025749 | 76.32 | 38 | 50.00 | 47.37 | 52.63 | 0.74861 |
| ensemble | 7 | 38/35 | -25.94315 | 10.976 | 1.2594315 | 0.083598 | 0.0222321 / 0.0494725 / 0.0303466 | 78.95 | 38 | 50.00 | 47.37 | 52.63 | 0.74861 |
| ensemble | 8 | 38/36 | -19.40355 | 12.570 | 1.1940355 | 0.22275 | 0.0262256 / 0.0567292 / 0.033906 | 78.95 | 38 | 44.74 | 52.63 | 52.63 | 0.33566 |
| ensemble | 9 | 37/35 | -29.47225 | 14.109 | 1.2947225 | 0.080842 | 0.0277016 / 0.0645464 / 0.0351776 | 78.38 | 37 | 48.65 | 59.46 | 59.46 | 0.18469 |
| ensemble | 10 | 37/34 | -29.90059 | 14.516 | 1.2990059 | 0.12141 | 0.0275483 / 0.064723 / 0.0379644 | 83.78 | 37 | 45.95 | 56.76 | 56.76 | 0.18893 |
| ensemble | 11 | 37/34 | -31.51786 | 14.939 | 1.3151786 | 0.14826 | 0.0274492 / 0.0676553 / 0.042189 | 83.78 | 37 | 48.65 | 54.05 | 54.05 | 0.51484 |
| ensemble | 12 | 37/35 | -17.15314 | 14.918 | 1.1715314 | 0.40483 | 0.0298515 / 0.0689302 / 0.0440441 | 78.38 | 37 | 54.05 | 54.05 | 54.05 | 1 |
| ets | 1 | 39/38 | -0.002596357 | 2.692 | 1.000026 | 0.39354 | 0.00572456 / 0.0143456 / 0.00798191 | 92.31 | 39 | 43.59 | 48.72 | 51.28 | 0.34254 |
| ets | 2 | 39/37 | -0.001246129 | 3.923 | 1.0000125 | 0.54678 | 0.00847716 / 0.0198361 / 0.00963699 | 87.18 | 39 | 48.72 | 38.46 | 61.54 | 0.10275 |
| ets | 3 | 39/37 | -0.001947908 | 4.396 | 1.0000195 | 0.25702 | 0.0109673 / 0.0225176 / 0.0146083 | 97.44 | 39 | 43.59 | 48.72 | 51.28 | 0.34254 |
| ets | 4 | 39/37 | -0.0001348705 | 6.354 | 1.0000013 | 0.91253 | 0.0146844 / 0.0344825 / 0.0171219 | 89.74 | 39 | 53.85 | 48.72 | 51.28 | 0.87301 |
| ets | 5 | 38/36 | -0.0005418341 | 7.191 | 1.0000054 | 0.58325 | 0.0189638 / 0.039669 / 0.0206905 | 92.11 | 38 | 52.63 | 47.37 | 52.63 | 1 |
| ets | 6 | 38/35 | -0.0002044897 | 7.247 | 1.000002 | 0.87206 | 0.0166696 / 0.0422931 / 0.0213675 | 86.84 | 38 | 57.89 | 47.37 | 52.63 | 0.62663 |
| ets | 7 | 38/35 | 0.0005306476 | 8.165 | 0.99999469 | 0.51684 | 0.019524 / 0.0431166 / 0.0274283 | 94.74 | 38 | 63.16 | 47.37 | 52.63 | 0.2552 |
| ets | 8 | 38/36 | 0.0003605918 | 9.784 | 0.99999639 | 0.63654 | 0.0229304 / 0.0557952 / 0.0303288 | 92.11 | 38 | 57.89 | 52.63 | 52.63 | 0.62663 |
| ets | 9 | 37/35 | 0.0005577839 | 10.078 | 0.99999442 | 0.42949 | 0.0291834 / 0.0598078 / 0.0291159 | 89.19 | 37 | 59.46 | 59.46 | 59.46 | 1 |
| ets | 10 | 37/34 | 0.0004096067 | 10.320 | 0.9999959 | 0.6156 | 0.0249129 / 0.0618596 / 0.034863 | 94.59 | 37 | 56.76 | 56.76 | 56.76 | 1 |
| ets | 11 | 37/34 | -4.077639e-05 | 10.468 | 1.0000004 | 0.95866 | 0.0272069 / 0.0618095 / 0.032475 | 91.89 | 37 | 54.05 | 54.05 | 54.05 | 1 |
| ets | 12 | 37/35 | 0.0002691788 | 11.739 | 0.99999731 | 0.68772 | 0.0286412 / 0.074701 / 0.0341285 | 94.59 | 37 | 54.05 | 54.05 | 54.05 | 1 |
| gbm | 1 | 39/38 | -12.56468 | 3.057 | 1.1256468 | 0.33828 | 0.00697599 / 0.0148763 / 0.00918493 | 76.92 | 39 | 41.03 | 48.72 | 51.28 | 0.20507 |
| gbm | 2 | 39/37 | -31.97327 | 5.285 | 1.3197327 | 0.068425 | 0.0110246 / 0.0255198 / 0.0129732 | 74.36 | 39 | 48.72 | 38.46 | 61.54 | 0.10275 |
| gbm | 3 | 39/37 | -38.94012 | 6.264 | 1.3894012 | 0.06133 | 0.0133782 / 0.0302738 / 0.0185408 | 89.74 | 39 | 48.72 | 48.72 | 51.28 | 0.75207 |
| gbm | 4 | 39/37 | -29.10772 | 8.449 | 1.2910772 | 0.045581 | 0.0141582 / 0.038898 / 0.0221107 | 82.05 | 39 | 53.85 | 48.72 | 51.28 | 0.87301 |
| gbm | 5 | 38/36 | -28.72728 | 9.659 | 1.2872728 | 0.056821 | 0.0206032 / 0.0450774 / 0.0237175 | 81.58 | 38 | 50.00 | 47.37 | 52.63 | 0.74861 |
| gbm | 6 | 38/35 | -49.36023 | 11.490 | 1.4936023 | 0.0051298 | 0.0213221 / 0.0537846 / 0.0293699 | 73.68 | 38 | 50.00 | 47.37 | 52.63 | 0.74861 |
| gbm | 7 | 38/35 | -44.65139 | 12.744 | 1.4465139 | 0.068119 | 0.0270321 / 0.0584707 / 0.0338706 | 73.68 | 38 | 50.00 | 47.37 | 52.63 | 0.74861 |
| gbm | 8 | 38/36 | -35.72079 | 14.378 | 1.3572079 | 0.10294 | 0.0292782 / 0.0659048 / 0.0370574 | 73.68 | 38 | 44.74 | 52.63 | 52.63 | 0.33566 |
| gbm | 9 | 37/35 | -46.7042 | 15.974 | 1.467042 | 0.03991 | 0.0297585 / 0.0734943 / 0.0382985 | 75.68 | 37 | 43.24 | 59.46 | 59.46 | 0.063909 |
| gbm | 10 | 37/34 | -50.47898 | 16.729 | 1.5047898 | 0.04198 | 0.0288727 / 0.0780926 / 0.0440328 | 81.08 | 37 | 45.95 | 56.76 | 56.76 | 0.18893 |
| gbm | 11 | 37/34 | -53.11298 | 17.260 | 1.5311298 | 0.040355 | 0.0289035 / 0.0806856 / 0.0484356 | 86.49 | 37 | 54.05 | 54.05 | 54.05 | 1 |
| gbm | 12 | 37/35 | -28.86371 | 16.249 | 1.2886371 | 0.27616 | 0.0288235 / 0.0763127 / 0.0501561 | 86.49 | 37 | 59.46 | 54.05 | 54.05 | 0.62135 |
| lgbm | 1 | 39/38 | -8.380391 | 2.935 | 1.0838039 | 0.43275 | 0.00611007 / 0.0147412 / 0.00850468 | 87.18 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| lgbm | 2 | 39/37 | -15.36372 | 4.592 | 1.1536372 | 0.29029 | 0.0101454 / 0.0214914 / 0.0120794 | 84.62 | 39 | 51.28 | 38.46 | 61.54 | 0.19188 |
| lgbm | 3 | 39/37 | -28.72606 | 5.767 | 1.2872606 | 0.12145 | 0.0109743 / 0.0265485 / 0.0171899 | 89.74 | 39 | 48.72 | 48.72 | 51.28 | 0.75207 |
| lgbm | 4 | 39/37 | -17.43343 | 7.658 | 1.1743343 | 0.11242 | 0.0143707 / 0.0366592 / 0.0192995 | 79.49 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| lgbm | 5 | 38/36 | -17.62573 | 8.773 | 1.1762573 | 0.16483 | 0.0186165 / 0.0427809 / 0.0221713 | 89.47 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| lgbm | 6 | 38/35 | -29.12863 | 9.755 | 1.2912863 | 0.01603 | 0.018882 / 0.0481382 / 0.0266835 | 78.95 | 38 | 52.63 | 47.37 | 52.63 | 1 |
| lgbm | 7 | 38/35 | -27.59345 | 11.035 | 1.2759345 | 0.034793 | 0.0211108 / 0.0504645 / 0.0316321 | 71.05 | 38 | 44.74 | 47.37 | 52.63 | 0.33566 |
| lgbm | 8 | 38/36 | -23.13724 | 12.831 | 1.2313724 | 0.090873 | 0.0250017 / 0.0623555 / 0.0343362 | 84.21 | 38 | 44.74 | 52.63 | 52.63 | 0.33566 |
| lgbm | 9 | 37/35 | -27.54015 | 13.831 | 1.2754015 | 0.10229 | 0.0279436 / 0.0649403 / 0.0356171 | 75.68 | 37 | 54.05 | 59.46 | 59.46 | 0.50759 |
| lgbm | 10 | 37/34 | -36.47196 | 15.162 | 1.3647196 | 0.043096 | 0.0307876 / 0.0671477 / 0.0393396 | 83.78 | 37 | 48.65 | 56.76 | 56.76 | 0.32487 |
| lgbm | 11 | 37/34 | -37.96355 | 15.562 | 1.3796355 | 0.081505 | 0.0288416 / 0.0704055 / 0.0422447 | 83.78 | 37 | 51.35 | 54.05 | 54.05 | 0.7448 |
| lgbm | 12 | 37/35 | -26.28964 | 16.145 | 1.2628964 | 0.22344 | 0.0299046 / 0.0733514 / 0.0441127 | 81.08 | 37 | 48.65 | 54.05 | 54.05 | 0.51484 |
| lgbm_quantile | 1 | 39/38 | -9.6814 | 2.956 | 1.096814 | 0.1177 | 0.00579032 / 0.015436 / 0.00741447 | 87.18 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| lgbm_quantile | 2 | 39/37 | -6.682901 | 4.185 | 1.066829 | 0.55135 | 0.00905022 / 0.0205489 / 0.0114758 | 89.74 | 39 | 43.59 | 38.46 | 61.54 | 0.030934 |
| lgbm_quantile | 3 | 39/37 | -17.6411 | 5.189 | 1.176411 | 0.14044 | 0.0116815 / 0.0245649 / 0.0166691 | 92.31 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| lgbm_quantile | 4 | 39/37 | -14.40453 | 7.340 | 1.1440453 | 0.21148 | 0.0159106 / 0.0397715 / 0.0202348 | 82.05 | 39 | 53.85 | 48.72 | 51.28 | 0.87301 |
| lgbm_quantile | 5 | 38/36 | -8.679287 | 7.874 | 1.0867929 | 0.49166 | 0.0187583 / 0.0423857 / 0.0233455 | 86.84 | 38 | 57.89 | 47.37 | 52.63 | 0.62663 |
| lgbm_quantile | 6 | 38/35 | -21.46894 | 8.893 | 1.2146894 | 0.11261 | 0.0173264 / 0.0487628 / 0.0270978 | 84.21 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| lgbm_quantile | 7 | 38/35 | -19.90532 | 10.114 | 1.1990532 | 0.14001 | 0.0194617 / 0.0524731 / 0.0309836 | 86.84 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| lgbm_quantile | 8 | 38/36 | -16.69731 | 11.952 | 1.1669731 | 0.070579 | 0.0212317 / 0.059616 / 0.0329496 | 81.58 | 38 | 42.11 | 52.63 | 52.63 | 0.19869 |
| lgbm_quantile | 9 | 37/35 | -17.08758 | 12.206 | 1.1708758 | 0.1388 | 0.0237177 / 0.0624139 / 0.033175 | 81.08 | 37 | 40.54 | 59.46 | 59.46 | 0.028047 |
| lgbm_quantile | 10 | 37/34 | -16.52766 | 12.522 | 1.1652766 | 0.14078 | 0.0248591 / 0.0616532 / 0.0374421 | 91.89 | 37 | 45.95 | 56.76 | 56.76 | 0.18893 |
| lgbm_quantile | 11 | 37/34 | -18.86217 | 13.022 | 1.1886217 | 0.054348 | 0.0281096 / 0.0627854 / 0.0376652 | 91.89 | 37 | 48.65 | 54.05 | 54.05 | 0.51484 |
| lgbm_quantile | 12 | 37/35 | -14.41708 | 14.120 | 1.1441708 | 0.17274 | 0.0284706 / 0.0699434 / 0.0395999 | 89.19 | 37 | 48.65 | 54.05 | 54.05 | 0.51484 |
| momentum | 1 | 39/38 | -9.977576 | 2.973 | 1.0997758 | 0.17265 | 0.0067082 / 0.0143384 / 0.00785586 | 92.31 | 39 | 38.46 | 48.72 | 51.28 | 0.11256 |
| momentum | 2 | 39/37 | -17.87146 | 4.661 | 1.1787146 | 0.049221 | 0.0112197 / 0.0213596 / 0.0118077 | 94.87 | 39 | 43.59 | 38.46 | 61.54 | 0.030934 |
| momentum | 3 | 39/37 | -31.12769 | 5.861 | 1.3112769 | 0.04014 | 0.0180157 / 0.0276633 / 0.018961 | 97.44 | 39 | 38.46 | 48.72 | 51.28 | 0.11256 |
| momentum | 4 | 39/37 | -21.5134 | 7.834 | 1.215134 | 0.080241 | 0.0207992 / 0.0377601 / 0.0227592 | 97.44 | 39 | 43.59 | 48.72 | 51.28 | 0.34254 |
| momentum | 5 | 38/36 | -28.89845 | 9.468 | 1.2889845 | 0.02269 | 0.0226646 / 0.0466488 / 0.0231081 | 94.74 | 38 | 39.47 | 47.37 | 52.63 | 0.10757 |
| momentum | 6 | 38/35 | -37.80572 | 10.246 | 1.3780572 | 0.0025855 | 0.0286775 / 0.0490106 / 0.0295722 | 100.00 | 38 | 44.74 | 47.37 | 52.63 | 0.33566 |
| momentum | 7 | 38/35 | -38.6118 | 11.754 | 1.386118 | 0.018112 | 0.0336222 / 0.05602 / 0.0323061 | 94.74 | 38 | 44.74 | 47.37 | 52.63 | 0.33566 |
| momentum | 8 | 38/36 | -38.7156 | 14.127 | 1.387156 | 0.014976 | 0.0393928 / 0.0697019 / 0.0411364 | 94.74 | 38 | 44.74 | 52.63 | 52.63 | 0.33566 |
| momentum | 9 | 37/35 | -47.86173 | 15.637 | 1.4786173 | 0.0098934 | 0.0451337 / 0.0768502 / 0.0408512 | 94.59 | 37 | 45.95 | 59.46 | 59.46 | 0.097106 |
| momentum | 10 | 37/34 | -53.05279 | 16.751 | 1.5305279 | 0.012052 | 0.0474632 / 0.0815792 / 0.0473355 | 97.30 | 37 | 43.24 | 56.76 | 56.76 | 0.1002 |
| momentum | 11 | 37/34 | -68.05687 | 18.952 | 1.6805687 | 0.011514 | 0.0543208 / 0.0924126 / 0.053008 | 100.00 | 37 | 40.54 | 54.05 | 54.05 | 0.10228 |
| momentum | 12 | 37/35 | -61.95467 | 20.687 | 1.6195467 | 0.020899 | 0.0628 / 0.101719 / 0.0562361 | 100.00 | 37 | 40.54 | 54.05 | 54.05 | 0.10228 |
| ridge | 1 | 39/38 | -5.482575 | 2.862 | 1.0548257 | 0.40875 | 0.0059227 / 0.0140285 / 0.00702636 | 89.74 | 39 | 51.28 | 48.72 | 51.28 | 1 |
| ridge | 2 | 39/37 | -18.16037 | 4.723 | 1.1816037 | 0.047533 | 0.00815269 / 0.0201109 / 0.0105013 | 87.18 | 39 | 38.46 | 38.46 | 61.54 | 0.0045275 |
| ridge | 3 | 39/37 | -21.54868 | 5.484 | 1.2154868 | 0.034473 | 0.00988941 / 0.023935 / 0.0168502 | 92.31 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| ridge | 4 | 39/37 | -10.91906 | 7.299 | 1.1091906 | 0.23129 | 0.0151241 / 0.0337366 / 0.0183549 | 84.62 | 39 | 51.28 | 48.72 | 51.28 | 1 |
| ridge | 5 | 38/36 | -6.338391 | 7.990 | 1.0633839 | 0.46945 | 0.0172365 / 0.036953 / 0.0208872 | 84.21 | 38 | 55.26 | 47.37 | 52.63 | 0.87124 |
| ridge | 6 | 38/35 | -15.77523 | 8.829 | 1.1577523 | 0.18929 | 0.0169259 / 0.0416668 / 0.0232545 | 81.58 | 38 | 52.63 | 47.37 | 52.63 | 1 |
| ridge | 7 | 38/35 | -11.90076 | 9.729 | 1.1190076 | 0.28431 | 0.0211004 / 0.0446324 / 0.02704 | 84.21 | 38 | 52.63 | 47.37 | 52.63 | 1 |
| ridge | 8 | 38/36 | -4.928985 | 11.062 | 1.0492899 | 0.74474 | 0.0263859 / 0.0521063 / 0.0307546 | 78.95 | 38 | 47.37 | 52.63 | 52.63 | 0.52134 |
| ridge | 9 | 37/35 | -15.52516 | 12.673 | 1.1552516 | 0.32847 | 0.0293497 / 0.0561259 / 0.0321551 | 72.97 | 37 | 54.05 | 59.46 | 59.46 | 0.50759 |
| ridge | 10 | 37/34 | -14.04903 | 12.887 | 1.1404903 | 0.50761 | 0.0273022 / 0.0568072 / 0.0339403 | 83.78 | 37 | 54.05 | 56.76 | 56.76 | 0.74303 |
| ridge | 11 | 37/34 | -14.77476 | 13.211 | 1.1477476 | 0.52202 | 0.0273645 / 0.057772 / 0.0362974 | 83.78 | 37 | 56.76 | 54.05 | 54.05 | 0.86929 |
| ridge | 12 | 37/35 | -7.650934 | 13.919 | 1.0765093 | 0.72935 | 0.0308888 / 0.0642563 / 0.0383491 | 78.38 | 37 | 56.76 | 54.05 | 54.05 | 0.86929 |
| ridge_arrivals | 1 | 39/38 | -5.424659 | 2.860 | 1.0542466 | 0.41343 | 0.00592434 / 0.0140274 / 0.00702479 | 89.74 | 39 | 51.28 | 48.72 | 51.28 | 1 |
| ridge_arrivals | 2 | 39/37 | -18.27771 | 4.728 | 1.1827771 | 0.046185 | 0.00816298 / 0.0201157 / 0.0105065 | 87.18 | 39 | 38.46 | 38.46 | 61.54 | 0.0045275 |
| ridge_arrivals | 3 | 39/37 | -21.44273 | 5.479 | 1.2144273 | 0.035012 | 0.00989163 / 0.0239391 / 0.0168418 | 92.31 | 39 | 46.15 | 48.72 | 51.28 | 0.52727 |
| ridge_arrivals | 4 | 39/37 | -10.90943 | 7.298 | 1.1090943 | 0.23132 | 0.0151296 / 0.0337492 / 0.0183502 | 84.62 | 39 | 51.28 | 48.72 | 51.28 | 1 |
| ridge_arrivals | 5 | 38/36 | -6.316275 | 7.988 | 1.0631628 | 0.47052 | 0.0172394 / 0.0369597 / 0.0208846 | 84.21 | 38 | 55.26 | 47.37 | 52.63 | 0.87124 |
| ridge_arrivals | 6 | 38/35 | -15.74805 | 8.827 | 1.1574805 | 0.18977 | 0.0169331 / 0.0416866 / 0.0232509 | 81.58 | 38 | 52.63 | 47.37 | 52.63 | 1 |
| ridge_arrivals | 7 | 38/35 | -11.89272 | 9.728 | 1.1189272 | 0.28431 | 0.0211223 / 0.0446602 / 0.0270411 | 84.21 | 38 | 52.63 | 47.37 | 52.63 | 1 |
| ridge_arrivals | 8 | 38/36 | -4.965785 | 11.065 | 1.0496578 | 0.74253 | 0.0264034 / 0.052146 / 0.0307592 | 78.95 | 38 | 47.37 | 52.63 | 52.63 | 0.52134 |
| ridge_arrivals | 9 | 37/35 | -15.54233 | 12.675 | 1.1554233 | 0.32734 | 0.0293523 / 0.0561397 / 0.0321447 | 72.97 | 37 | 54.05 | 59.46 | 59.46 | 0.50759 |
| ridge_arrivals | 10 | 37/34 | -14.00767 | 12.883 | 1.1400767 | 0.50802 | 0.0273184 / 0.0568124 / 0.0339303 | 83.78 | 37 | 54.05 | 56.76 | 56.76 | 0.74303 |
| ridge_arrivals | 11 | 37/34 | -14.78879 | 13.213 | 1.1478879 | 0.5218 | 0.0273786 / 0.0577821 / 0.0363012 | 83.78 | 37 | 56.76 | 54.05 | 54.05 | 0.86929 |
| ridge_arrivals | 12 | 37/35 | -7.719389 | 13.929 | 1.0771939 | 0.72782 | 0.0308951 / 0.0642387 / 0.0383779 | 78.38 | 37 | 56.76 | 54.05 | 54.05 | 0.86929 |
| seasonal_naive | 1 | 39/38 | -938.5718 | 22.917 | 10.385718 | 2.8345e-08 | 0.0854726 / 0.185937 / 0.0623573 | 76.92 | 39 | 61.54 | 48.72 | 51.28 | 0.26194 |
| seasonal_naive | 2 | 39/37 | -593.6219 | 22.514 | 6.936219 | 1.5037e-05 | 0.082346 / 0.158926 / 0.0564337 | 82.05 | 39 | 58.97 | 38.46 | 61.54 | 0.7444 |
| seasonal_naive | 3 | 39/37 | -513.2178 | 22.496 | 6.1321783 | 8.369e-05 | 0.0841755 / 0.172738 / 0.0537013 | 76.92 | 39 | 53.85 | 48.72 | 51.28 | 0.87301 |
| seasonal_naive | 4 | 39/37 | -334.7903 | 23.276 | 4.3479026 | 0.00036579 | 0.0824117 / 0.179572 / 0.0510257 | 82.05 | 39 | 48.72 | 48.72 | 51.28 | 0.75207 |
| seasonal_naive | 5 | 38/36 | -268.6145 | 22.263 | 3.6861451 | 0.001614 | 0.0848772 / 0.180604 / 0.058446 | 78.95 | 38 | 50.00 | 47.37 | 52.63 | 0.74861 |
| seasonal_naive | 6 | 38/35 | -252.3716 | 21.700 | 3.5237158 | 0.0038506 | 0.0772033 / 0.160988 / 0.0521829 | 84.21 | 38 | 57.89 | 47.37 | 52.63 | 0.62663 |
| seasonal_naive | 7 | 38/35 | -212.3704 | 21.884 | 3.1237036 | 0.0045321 | 0.0780339 / 0.169564 / 0.0526524 | 78.95 | 38 | 57.89 | 47.37 | 52.63 | 0.62663 |
| seasonal_naive | 8 | 38/36 | -169.5324 | 22.776 | 2.6953243 | 0.010494 | 0.0750672 / 0.179593 / 0.052207 | 81.58 | 38 | 44.74 | 52.63 | 52.63 | 0.33566 |
| seasonal_naive | 9 | 37/35 | -152.5803 | 21.869 | 2.5258027 | 0.021331 | 0.0783981 / 0.180519 / 0.0591124 | 78.38 | 37 | 43.24 | 59.46 | 59.46 | 0.063909 |
| seasonal_naive | 10 | 37/34 | -140.1219 | 21.442 | 2.4012195 | 0.032718 | 0.0732309 / 0.158237 / 0.0530754 | 83.78 | 37 | 48.65 | 56.76 | 56.76 | 0.32487 |
| seasonal_naive | 11 | 37/34 | -137.8242 | 21.729 | 2.3782417 | 0.022592 | 0.0693736 / 0.164646 / 0.0533123 | 78.38 | 37 | 51.35 | 54.05 | 54.05 | 0.7448 |
| seasonal_naive | 12 | 37/35 | -119.7984 | 22.717 | 2.1979844 | 0.036193 | 0.0715405 / 0.17493 / 0.0527355 | 81.08 | 37 | 51.35 | 54.05 | 54.05 | 0.7448 |
| theta | 1 | 39/38 | -0.4516696 | 2.705 | 1.0045167 | 0.33915 | 0.0057726 / 0.0143291 / 0.0079839 | 94.87 | 39 | 43.59 | 48.72 | 51.28 | 0.34254 |
| theta | 2 | 39/37 | -1.201032 | 3.975 | 1.0120103 | 0.022023 | 0.0084481 / 0.0199871 / 0.00972073 | 87.18 | 39 | 38.46 | 38.46 | 61.54 | 0.0045275 |
| theta | 3 | 39/37 | -0.7050333 | 4.436 | 1.0070503 | 0.28423 | 0.0111398 / 0.0226068 / 0.0147018 | 97.44 | 39 | 48.72 | 48.72 | 51.28 | 0.75207 |
| theta | 4 | 39/37 | -0.3156027 | 6.391 | 1.003156 | 0.64748 | 0.0146716 / 0.0346684 / 0.0172267 | 89.74 | 39 | 48.72 | 48.72 | 51.28 | 0.75207 |
| theta | 5 | 38/36 | -0.5618242 | 7.256 | 1.0056182 | 0.47773 | 0.01891 / 0.0405336 / 0.0208217 | 92.11 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| theta | 6 | 38/35 | -0.7674648 | 7.334 | 1.0076746 | 0.45721 | 0.0168985 / 0.042988 / 0.0214727 | 86.84 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| theta | 7 | 38/35 | -0.2669546 | 8.226 | 1.0026695 | 0.81485 | 0.0197938 / 0.043785 / 0.0275338 | 94.74 | 38 | 47.37 | 47.37 | 52.63 | 0.52134 |
| theta | 8 | 38/36 | 0.1549358 | 9.821 | 0.99845064 | 0.88037 | 0.0231083 / 0.0569103 / 0.0304803 | 92.11 | 38 | 52.63 | 52.63 | 52.63 | 1 |
| theta | 9 | 37/35 | 0.9510899 | 10.039 | 0.9904891 | 0.46385 | 0.029035 / 0.0608734 / 0.0292358 | 89.19 | 37 | 59.46 | 59.46 | 59.46 | 1 |
| theta | 10 | 37/34 | 0.8436537 | 10.299 | 0.99156346 | 0.52948 | 0.0262652 / 0.0623709 / 0.0351235 | 94.59 | 37 | 56.76 | 56.76 | 56.76 | 1 |
| theta | 11 | 37/34 | 0.1909718 | 10.524 | 0.99809028 | 0.90165 | 0.028189 / 0.0635253 / 0.0327271 | 91.89 | 37 | 54.05 | 54.05 | 54.05 | 1 |
| theta | 12 | 37/35 | 0.3680149 | 11.789 | 0.99631985 | 0.82348 | 0.0295259 / 0.0765528 / 0.034318 | 94.59 | 37 | 54.05 | 54.05 | 54.05 | 1 |

### since_2020

| Model | h | Scored / cal n | Skill % | MAPE % | MASE | DM p | Pinball q10 / q50 / q90 | Cov. % | Calls | Hit % | Up % | Base % | Binom. p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| naive | 1 | 86/18 | 0 | 3.599 | 1 | — | 0.00813004 / 0.0201261 / 0.0111146 | 80.23 | 0 | — | 43.02 | — | — |
| naive | 2 | 86/18 | 0 | 5.986 | 1 | — | 0.014728 / 0.0338211 / 0.0162874 | 59.30 | 0 | — | 45.35 | — | — |
| naive | 3 | 84/17 | 0 | 7.407 | 1 | — | 0.0183599 / 0.0415372 / 0.021112 | 70.24 | 0 | — | 41.67 | — | — |
| naive | 4 | 83/17 | 0 | 8.718 | 1 | — | 0.016609 / 0.0554717 / 0.0270936 | 85.54 | 0 | — | 49.40 | — | — |
| naive | 5 | 83/17 | 0 | 9.480 | 1 | — | 0.0201177 / 0.0589412 / 0.0301168 | 81.93 | 0 | — | 45.78 | — | — |
| naive | 6 | 83/17 | 0 | 10.836 | 1 | — | 0.0232113 / 0.0717639 / 0.0292785 | 73.49 | 0 | — | 50.60 | — | — |
| naive | 7 | 81/16 | 0 | 11.810 | 1 | — | 0.0296028 / 0.0742134 / 0.0357782 | 70.37 | 0 | — | 50.62 | — | — |
| naive | 8 | 80/16 | 0 | 12.482 | 1 | — | 0.0257412 / 0.0742257 / 0.0427498 | 80.00 | 0 | — | 45.00 | — | — |
| naive | 9 | 81/16 | 0 | 13.133 | 1 | — | 0.0312767 / 0.0762954 / 0.049847 | 76.54 | 0 | — | 43.21 | — | — |
| naive | 10 | 81/16 | 0 | 13.889 | 1 | — | 0.035388 / 0.080151 / 0.0485723 | 72.84 | 0 | — | 49.38 | — | — |
| naive | 11 | 79/15 | 0 | 14.346 | 1 | — | 0.0385689 / 0.0840267 / 0.0469443 | 73.42 | 0 | — | 50.63 | — | — |
| naive | 12 | 78/15 | 0 | 14.200 | 1 | — | 0.0465408 / 0.0839015 / 0.0501845 | 58.97 | 0 | — | 50.00 | — | — |
| arima | 1 | 86/18 | -3.024351 | 3.678 | 1.0302435 | 0.35389 | 0.00845197 / 0.0214957 / 0.0128056 | 76.74 | 86 | 59.30 | 43.02 | 56.98 | 0.74412 |
| arima | 2 | 86/18 | -2.629712 | 6.104 | 1.0262971 | 0.2405 | 0.0122956 / 0.0343563 / 0.0170668 | 69.77 | 86 | 52.33 | 45.35 | 54.65 | 0.66663 |
| arima | 3 | 84/17 | -1.76672 | 7.498 | 1.0176672 | 0.37357 | 0.0177386 / 0.0406718 / 0.0238876 | 73.81 | 84 | 55.95 | 41.67 | 58.33 | 0.65964 |
| arima | 4 | 83/17 | -2.519798 | 8.909 | 1.025198 | 0.20181 | 0.0167441 / 0.0539489 / 0.0305596 | 90.36 | 83 | 48.19 | 49.40 | 50.60 | 0.66271 |
| arima | 5 | 83/17 | -2.004546 | 9.646 | 1.0200455 | 0.29894 | 0.0204069 / 0.0585621 / 0.0311211 | 81.93 | 83 | 54.22 | 45.78 | 54.22 | 1 |
| arima | 6 | 83/17 | -1.344668 | 10.961 | 1.0134467 | 0.4495 | 0.0235815 / 0.0685734 / 0.0303749 | 74.70 | 83 | 54.22 | 50.60 | 50.60 | 0.58337 |
| arima | 7 | 81/16 | -1.474 | 11.964 | 1.01474 | 0.39122 | 0.0298277 / 0.0762231 / 0.0359362 | 69.14 | 81 | 54.32 | 50.62 | 50.62 | 0.57876 |
| arima | 8 | 80/16 | -1.684421 | 12.668 | 1.0168442 | 0.32958 | 0.0265405 / 0.0743127 / 0.0438025 | 81.25 | 80 | 50.00 | 45.00 | 55.00 | 0.37135 |
| arima | 9 | 81/16 | -1.436069 | 13.308 | 1.0143607 | 0.38403 | 0.0315441 / 0.0767824 / 0.0499838 | 76.54 | 81 | 49.38 | 43.21 | 56.79 | 0.18041 |
| arima | 10 | 81/16 | -1.287101 | 14.057 | 1.012871 | 0.4178 | 0.0354004 / 0.0809178 / 0.0483908 | 76.54 | 81 | 50.62 | 49.38 | 50.62 | 1 |
| arima | 11 | 79/15 | -1.180926 | 14.509 | 1.0118093 | 0.46093 | 0.0386127 / 0.0888647 / 0.0468021 | 73.42 | 79 | 51.90 | 50.63 | 50.63 | 0.91051 |
| arima | 12 | 78/15 | -1.198777 | 14.355 | 1.0119878 | 0.40978 | 0.0450586 / 0.0870506 / 0.0499844 | 64.10 | 78 | 48.72 | 50.00 | 50.00 | 0.90995 |
| chronos | 1 | 86/18 | -23.61892 | 4.483 | 1.2361892 | 0.0016549 | 0.0108614 / 0.0244158 / 0.0121944 | 70.93 | 86 | 45.35 | 43.02 | 56.98 | 0.037896 |
| chronos | 2 | 86/18 | -5.332537 | 6.385 | 1.0533254 | 0.29931 | 0.0150174 / 0.0350421 / 0.0168806 | 59.30 | 86 | 50.00 | 45.35 | 54.65 | 0.38876 |
| chronos | 3 | 84/17 | -6.291857 | 7.971 | 1.0629186 | 0.1249 | 0.0177178 / 0.0403187 / 0.0222707 | 69.05 | 84 | 48.81 | 41.67 | 58.33 | 0.096306 |
| chronos | 4 | 83/17 | -4.302804 | 9.265 | 1.043028 | 0.26581 | 0.0179318 / 0.0521243 / 0.0276042 | 87.95 | 83 | 51.81 | 49.40 | 50.60 | 0.91268 |
| chronos | 5 | 83/17 | -6.227083 | 10.319 | 1.0622708 | 0.11249 | 0.0219675 / 0.0632938 / 0.0311229 | 83.13 | 83 | 44.58 | 45.78 | 54.22 | 0.097863 |
| chronos | 6 | 83/17 | -5.041137 | 11.683 | 1.0504114 | 0.24635 | 0.0231009 / 0.0655503 / 0.0314891 | 75.90 | 83 | 46.99 | 50.60 | 50.60 | 0.51285 |
| chronos | 7 | 81/16 | -4.557346 | 12.686 | 1.0455735 | 0.26905 | 0.0277327 / 0.0673486 / 0.0367754 | 80.25 | 81 | 45.68 | 50.62 | 50.62 | 0.37702 |
| chronos | 8 | 80/16 | -5.74037 | 13.599 | 1.0574037 | 0.22421 | 0.0266731 / 0.0736343 / 0.0427018 | 90.00 | 80 | 45.00 | 45.00 | 55.00 | 0.091247 |
| chronos | 9 | 81/16 | -9.076914 | 14.791 | 1.0907691 | 0.091068 | 0.0284218 / 0.0782906 / 0.0492575 | 90.12 | 81 | 43.21 | 43.21 | 56.79 | 0.017953 |
| chronos | 10 | 81/16 | -9.074015 | 15.709 | 1.0907402 | 0.1048 | 0.0315123 / 0.0843247 / 0.0481003 | 82.72 | 81 | 43.21 | 49.38 | 50.62 | 0.18472 |
| chronos | 11 | 79/15 | -8.435089 | 16.183 | 1.0843509 | 0.17408 | 0.0355104 / 0.086458 / 0.0479203 | 84.81 | 79 | 45.57 | 50.63 | 50.63 | 0.37111 |
| chronos | 12 | 78/15 | -8.819127 | 16.039 | 1.0881913 | 0.15124 | 0.0328873 / 0.0862479 / 0.0528902 | 83.33 | 78 | 44.87 | 50.00 | 50.00 | 0.42821 |
| drift | 1 | 86/18 | -2.910784 | 3.702 | 1.0291078 | 0.26881 | 0.00834427 / 0.0189163 / 0.0106977 | 82.56 | 86 | 48.84 | 43.02 | 56.98 | 0.12896 |
| drift | 2 | 86/18 | -2.608156 | 6.151 | 1.0260816 | 0.42752 | 0.0133894 / 0.032025 / 0.0185536 | 63.95 | 86 | 55.81 | 45.35 | 54.65 | 0.91384 |
| drift | 3 | 84/17 | -4.560647 | 7.790 | 1.0456065 | 0.29646 | 0.017993 / 0.0395224 / 0.0211258 | 77.38 | 84 | 51.19 | 41.67 | 58.33 | 0.18615 |
| drift | 4 | 83/17 | -5.155849 | 9.240 | 1.0515585 | 0.29729 | 0.0210598 / 0.0505144 / 0.025812 | 85.54 | 83 | 51.81 | 49.40 | 50.60 | 0.91268 |
| drift | 5 | 83/17 | -7.974581 | 10.341 | 1.0797458 | 0.13659 | 0.022777 / 0.0561029 / 0.0281714 | 79.52 | 83 | 48.19 | 45.78 | 54.22 | 0.27315 |
| drift | 6 | 83/17 | -10.54945 | 12.170 | 1.1054945 | 0.034405 | 0.0268359 / 0.0612265 / 0.0304888 | 74.70 | 83 | 48.19 | 50.60 | 50.60 | 0.66271 |
| drift | 7 | 81/16 | -11.11024 | 13.417 | 1.1111024 | 0.052873 | 0.031664 / 0.0672348 / 0.0341296 | 79.01 | 81 | 49.38 | 50.62 | 50.62 | 0.82533 |
| drift | 8 | 80/16 | -11.08083 | 14.149 | 1.1108083 | 0.081523 | 0.0352369 / 0.0726173 / 0.0382507 | 88.75 | 80 | 51.25 | 45.00 | 55.00 | 0.50266 |
| drift | 9 | 81/16 | -12.79095 | 15.137 | 1.1279095 | 0.057033 | 0.0345983 / 0.0771431 / 0.0420809 | 88.89 | 81 | 53.09 | 43.21 | 56.79 | 0.50331 |
| drift | 10 | 81/16 | -10.22074 | 15.745 | 1.1022074 | 0.18378 | 0.0405332 / 0.0802879 / 0.0416021 | 85.19 | 81 | 54.32 | 49.38 | 50.62 | 0.57876 |
| drift | 11 | 79/15 | -13.24883 | 16.857 | 1.1324883 | 0.073934 | 0.0451685 / 0.0845264 / 0.0446751 | 84.81 | 79 | 51.90 | 50.63 | 50.63 | 0.91051 |
| drift | 12 | 78/15 | -13.55409 | 16.528 | 1.1355409 | 0.0408 | 0.0407637 / 0.0845032 / 0.0469368 | 84.62 | 78 | 53.85 | 50.00 | 50.00 | 0.57159 |
| ensemble | 1 | 86/18 | -9.501889 | 3.930 | 1.0950189 | 0.066316 | 0.00938268 / 0.0206793 / 0.0117881 | 73.26 | 86 | 58.14 | 43.02 | 56.98 | 0.91337 |
| ensemble | 2 | 86/18 | -6.738232 | 6.448 | 1.0673823 | 0.17545 | 0.0145199 / 0.0332529 / 0.0170269 | 68.60 | 86 | 50.00 | 45.35 | 54.65 | 0.38876 |
| ensemble | 3 | 84/17 | -0.3083121 | 7.611 | 1.0030831 | 0.94647 | 0.0186461 / 0.0466722 / 0.0207701 | 76.19 | 84 | 55.95 | 41.67 | 58.33 | 0.65964 |
| ensemble | 4 | 83/17 | -0.7983164 | 9.037 | 1.0079832 | 0.87697 | 0.0179041 / 0.0522598 / 0.0256138 | 74.70 | 83 | 54.22 | 49.40 | 50.60 | 0.58337 |
| ensemble | 5 | 83/17 | 1.65476 | 9.631 | 0.9834524 | 0.81921 | 0.0220783 / 0.0663849 / 0.0295004 | 80.72 | 83 | 53.01 | 45.78 | 54.22 | 0.82665 |
| ensemble | 6 | 83/17 | 1.652702 | 11.096 | 0.98347298 | 0.83113 | 0.025967 / 0.0784764 / 0.034321 | 75.90 | 83 | 55.42 | 50.60 | 50.60 | 0.44244 |
| ensemble | 7 | 81/16 | 0.5943755 | 12.285 | 0.99405624 | 0.94611 | 0.0376993 / 0.0750124 / 0.04577 | 65.43 | 81 | 59.26 | 50.62 | 50.62 | 0.14813 |
| ensemble | 8 | 80/16 | -2.283123 | 13.532 | 1.0228312 | 0.822 | 0.0250609 / 0.0885529 / 0.0493645 | 88.75 | 80 | 56.25 | 45.00 | 55.00 | 0.91063 |
| ensemble | 9 | 81/16 | -3.584607 | 14.484 | 1.0358461 | 0.7435 | 0.0271762 / 0.0958581 / 0.0598059 | 86.42 | 81 | 58.02 | 43.21 | 56.79 | 0.9108 |
| ensemble | 10 | 81/16 | -1.381614 | 15.003 | 1.0138161 | 0.89664 | 0.0370074 / 0.105186 / 0.0601908 | 75.31 | 81 | 67.90 | 49.38 | 50.62 | 0.0017993 |
| ensemble | 11 | 79/15 | -4.012314 | 16.001 | 1.0401231 | 0.70906 | 0.0410094 / 0.110008 / 0.061878 | 72.15 | 79 | 60.76 | 50.63 | 50.63 | 0.072948 |
| ensemble | 12 | 78/15 | -6.244873 | 16.291 | 1.0624487 | 0.5952 | 0.056987 / 0.113894 / 0.0654506 | 56.41 | 78 | 51.28 | 50.00 | 50.00 | 0.90995 |
| ets | 1 | 86/18 | -0.0001891102 | 3.599 | 1.0000019 | 0.92032 | 0.00813003 / 0.0201252 / 0.011113 | 80.23 | 86 | 40.70 | 43.02 | 56.98 | 0.0030554 |
| ets | 2 | 86/18 | 8.846266e-05 | 5.986 | 0.99999912 | 0.93967 | 0.0147277 / 0.0338212 / 0.0162873 | 59.30 | 86 | 47.67 | 45.35 | 54.65 | 0.19582 |
| ets | 3 | 84/17 | 0.000208998 | 7.407 | 0.99999791 | 0.80886 | 0.01836 / 0.0415379 / 0.0211114 | 70.24 | 84 | 44.05 | 41.67 | 58.33 | 0.010488 |
| ets | 4 | 83/17 | 0.000987445 | 8.718 | 0.99999013 | 0.20333 | 0.0166093 / 0.0554728 / 0.0270925 | 85.54 | 83 | 51.81 | 49.40 | 50.60 | 0.91268 |
| ets | 5 | 83/17 | 0.0005764376 | 9.480 | 0.99999424 | 0.46146 | 0.0201176 / 0.0589423 / 0.0301166 | 81.93 | 83 | 45.78 | 45.78 | 54.22 | 0.12469 |
| ets | 6 | 83/17 | 0.0002955578 | 10.836 | 0.99999704 | 0.68529 | 0.023211 / 0.0717689 / 0.0292783 | 73.49 | 83 | 45.78 | 50.60 | 50.60 | 0.38277 |
| ets | 7 | 81/16 | 0.0004212459 | 11.810 | 0.99999579 | 0.55595 | 0.0296029 / 0.0742091 / 0.0357786 | 70.37 | 81 | 45.68 | 50.62 | 50.62 | 0.37702 |
| ets | 8 | 80/16 | 0.0006036206 | 12.482 | 0.99999396 | 0.39241 | 0.0257408 / 0.0742263 / 0.0427497 | 80.00 | 80 | 50.00 | 45.00 | 55.00 | 0.37135 |
| ets | 9 | 81/16 | 0.0003643748 | 13.133 | 0.99999636 | 0.57739 | 0.0312766 / 0.0762957 / 0.0498473 | 76.54 | 81 | 50.62 | 43.21 | 56.79 | 0.26445 |
| ets | 10 | 81/16 | 0.000394184 | 13.889 | 0.99999606 | 0.52288 | 0.0353882 / 0.0801509 / 0.0485726 | 72.84 | 81 | 49.38 | 49.38 | 50.62 | 0.82533 |
| ets | 11 | 79/15 | 0.000254046 | 14.346 | 0.99999746 | 0.69347 | 0.0385689 / 0.0840273 / 0.0469448 | 73.42 | 79 | 48.10 | 50.63 | 50.63 | 0.65492 |
| ets | 12 | 78/15 | 0.0003031894 | 14.200 | 0.99999697 | 0.59233 | 0.0465415 / 0.0839019 / 0.0501846 | 58.97 | 78 | 51.28 | 50.00 | 50.00 | 0.90995 |
| gbm | 1 | 86/18 | -10.50836 | 3.970 | 1.1050836 | 0.10123 | 0.00921245 / 0.0219912 / 0.0115972 | 79.07 | 86 | 56.98 | 43.02 | 56.98 | 1 |
| gbm | 2 | 86/18 | -11.22342 | 6.740 | 1.1122342 | 0.063977 | 0.0165648 / 0.0339116 / 0.0168493 | 66.28 | 86 | 54.65 | 45.35 | 54.65 | 1 |
| gbm | 3 | 84/17 | -1.210701 | 7.701 | 1.012107 | 0.82795 | 0.0232652 / 0.0439384 / 0.021074 | 73.81 | 84 | 57.14 | 41.67 | 58.33 | 0.82572 |
| gbm | 4 | 83/17 | -0.6704016 | 9.058 | 1.006704 | 0.92326 | 0.0220598 / 0.0549886 / 0.0269308 | 72.29 | 83 | 56.63 | 49.40 | 50.60 | 0.3232 |
| gbm | 5 | 83/17 | -3.127111 | 10.101 | 1.0312711 | 0.7387 | 0.0235212 / 0.0790624 / 0.0312732 | 79.52 | 83 | 60.24 | 45.78 | 54.22 | 0.32149 |
| gbm | 6 | 83/17 | -2.317404 | 11.611 | 1.023174 | 0.82559 | 0.0277164 / 0.0840309 / 0.0369706 | 79.52 | 83 | 62.65 | 50.60 | 50.60 | 0.028465 |
| gbm | 7 | 81/16 | -5.688511 | 13.127 | 1.0568851 | 0.62323 | 0.0476841 / 0.0795541 / 0.0485636 | 59.26 | 81 | 59.26 | 50.62 | 50.62 | 0.14813 |
| gbm | 8 | 80/16 | -6.460816 | 14.200 | 1.0646082 | 0.58409 | 0.0264953 / 0.0944344 / 0.0506292 | 87.50 | 80 | 57.50 | 45.00 | 55.00 | 0.73629 |
| gbm | 9 | 81/16 | -10.52201 | 15.565 | 1.1052201 | 0.40448 | 0.0317055 / 0.100374 / 0.061631 | 75.31 | 81 | 61.73 | 43.21 | 56.79 | 0.43261 |
| gbm | 10 | 81/16 | -7.248893 | 15.942 | 1.0724889 | 0.54397 | 0.0491348 / 0.107956 / 0.0608652 | 66.67 | 81 | 67.90 | 49.38 | 50.62 | 0.0017993 |
| gbm | 11 | 79/15 | -13.79312 | 17.604 | 1.1379312 | 0.19541 | 0.0496476 / 0.125241 / 0.0639485 | 67.09 | 79 | 55.70 | 50.63 | 50.63 | 0.43111 |
| gbm | 12 | 78/15 | -15.13374 | 17.840 | 1.1513374 | 0.17473 | 0.068235 / 0.139389 / 0.0651505 | 51.28 | 78 | 56.41 | 50.00 | 50.00 | 0.30817 |
| lgbm | 1 | 86/18 | -6.204581 | 3.817 | 1.0620458 | 0.13114 | 0.0090117 / 0.020126 / 0.0116583 | 75.58 | 86 | 56.98 | 43.02 | 56.98 | 1 |
| lgbm | 2 | 86/18 | -4.869481 | 6.328 | 1.0486948 | 0.30722 | 0.0149885 / 0.0330065 / 0.0162757 | 63.95 | 86 | 54.65 | 45.35 | 54.65 | 1 |
| lgbm | 3 | 84/17 | -2.604229 | 7.745 | 1.0260423 | 0.59012 | 0.0198354 / 0.0443387 / 0.0225704 | 73.81 | 84 | 55.95 | 41.67 | 58.33 | 0.65964 |
| lgbm | 4 | 83/17 | -2.232737 | 9.106 | 1.0223274 | 0.6337 | 0.0197553 / 0.0514037 / 0.0266932 | 68.67 | 83 | 54.22 | 49.40 | 50.60 | 0.58337 |
| lgbm | 5 | 83/17 | 0.4918842 | 9.700 | 0.99508116 | 0.94002 | 0.0220956 / 0.0675715 / 0.0289223 | 77.11 | 83 | 53.01 | 45.78 | 54.22 | 0.82665 |
| lgbm | 6 | 83/17 | 1.544165 | 11.032 | 0.98455835 | 0.79071 | 0.0260916 / 0.0891253 / 0.0320112 | 77.11 | 83 | 59.04 | 50.60 | 50.60 | 0.15314 |
| lgbm | 7 | 81/16 | 1.866391 | 12.033 | 0.98133609 | 0.801 | 0.0341979 / 0.0740181 / 0.0441349 | 67.90 | 81 | 61.73 | 50.62 | 50.62 | 0.046145 |
| lgbm | 8 | 80/16 | -2.427347 | 13.423 | 1.0242735 | 0.79568 | 0.0241218 / 0.0816626 / 0.045178 | 83.75 | 80 | 58.75 | 45.00 | 55.00 | 0.57451 |
| lgbm | 9 | 81/16 | -6.404691 | 14.779 | 1.0640469 | 0.56044 | 0.0284506 / 0.0985497 / 0.0535477 | 82.72 | 81 | 58.02 | 43.21 | 56.79 | 0.9108 |
| lgbm | 10 | 81/16 | -9.070561 | 16.098 | 1.0907056 | 0.36691 | 0.0367478 / 0.11238 / 0.0566063 | 74.07 | 81 | 56.79 | 49.38 | 50.62 | 0.31728 |
| lgbm | 11 | 79/15 | -7.704927 | 16.311 | 1.0770493 | 0.46921 | 0.0348094 / 0.12136 / 0.0623192 | 77.22 | 79 | 58.23 | 50.63 | 50.63 | 0.21558 |
| lgbm | 12 | 78/15 | -9.015387 | 16.623 | 1.0901539 | 0.4216 | 0.056215 / 0.117559 / 0.071891 | 58.97 | 78 | 58.97 | 50.00 | 50.00 | 0.14054 |
| lgbm_quantile | 1 | 86/18 | -5.336801 | 3.791 | 1.053368 | 0.048349 | 0.00863967 / 0.0197605 / 0.0105036 | 74.42 | 86 | 50.00 | 43.02 | 56.98 | 0.19327 |
| lgbm_quantile | 2 | 86/18 | -2.660664 | 6.202 | 1.0266066 | 0.46405 | 0.0185961 / 0.0330342 / 0.0156941 | 51.16 | 86 | 55.81 | 45.35 | 54.65 | 0.91384 |
| lgbm_quantile | 3 | 84/17 | -0.2684662 | 7.531 | 1.0026847 | 0.95152 | 0.0183611 / 0.0474124 / 0.0207236 | 76.19 | 84 | 61.90 | 41.67 | 58.33 | 0.58034 |
| lgbm_quantile | 4 | 83/17 | -3.427088 | 9.142 | 1.0342709 | 0.45477 | 0.0152341 / 0.0546906 / 0.0246692 | 81.93 | 83 | 48.19 | 49.40 | 50.60 | 0.66271 |
| lgbm_quantile | 5 | 83/17 | -0.5529003 | 9.688 | 1.005529 | 0.92749 | 0.0212296 / 0.0639222 / 0.0284244 | 83.13 | 83 | 60.24 | 45.78 | 54.22 | 0.32149 |
| lgbm_quantile | 6 | 83/17 | -1.212016 | 11.205 | 1.0121202 | 0.84171 | 0.0226672 / 0.0705937 / 0.0305927 | 80.72 | 83 | 54.22 | 50.60 | 50.60 | 0.58337 |
| lgbm_quantile | 7 | 81/16 | 1.489014 | 11.852 | 0.98510986 | 0.83526 | 0.0269647 / 0.062962 / 0.0409728 | 80.25 | 81 | 54.32 | 50.62 | 50.62 | 0.57876 |
| lgbm_quantile | 8 | 80/16 | -1.850086 | 13.155 | 1.0185009 | 0.77092 | 0.0228138 / 0.0774574 / 0.0444733 | 91.25 | 80 | 52.50 | 45.00 | 55.00 | 0.65502 |
| lgbm_quantile | 9 | 81/16 | -5.260342 | 14.421 | 1.0526034 | 0.47968 | 0.0261154 / 0.0968105 / 0.050941 | 83.95 | 81 | 53.09 | 43.21 | 56.79 | 0.50331 |
| lgbm_quantile | 10 | 81/16 | -4.513444 | 15.236 | 1.0451344 | 0.50146 | 0.0303 / 0.104735 / 0.0500042 | 81.48 | 81 | 58.02 | 49.38 | 50.62 | 0.22136 |
| lgbm_quantile | 11 | 79/15 | -3.996673 | 15.708 | 1.0399667 | 0.5343 | 0.036267 / 0.11471 / 0.056469 | 69.62 | 79 | 54.43 | 50.63 | 50.63 | 0.574 |
| lgbm_quantile | 12 | 78/15 | -4.574594 | 15.764 | 1.0457459 | 0.53579 | 0.0426207 / 0.106492 / 0.0622207 | 66.67 | 78 | 56.41 | 50.00 | 50.00 | 0.30817 |
| momentum | 1 | 86/18 | -10.12561 | 3.961 | 1.1012561 | 0.020095 | 0.0100039 / 0.0197109 / 0.0115625 | 70.93 | 82 | 51.22 | 43.02 | 56.10 | 0.37592 |
| momentum | 2 | 86/18 | -16.64061 | 7.007 | 1.1664061 | 0.002335 | 0.0134557 / 0.036108 / 0.0189664 | 73.26 | 82 | 45.12 | 45.35 | 54.88 | 0.095411 |
| momentum | 3 | 84/17 | -25.03875 | 9.361 | 1.2503875 | 0.00095822 | 0.0203221 / 0.0470296 / 0.023733 | 75.00 | 80 | 42.50 | 41.67 | 57.50 | 0.0088726 |
| momentum | 4 | 83/17 | -29.6075 | 11.493 | 1.296075 | 0.0023919 | 0.0252051 / 0.0576089 / 0.0304217 | 81.93 | 79 | 39.24 | 49.40 | 50.63 | 0.055081 |
| momentum | 5 | 83/17 | -34.92425 | 13.081 | 1.3492425 | 0.0022729 | 0.0297098 / 0.0648641 / 0.0345577 | 85.54 | 79 | 43.04 | 45.78 | 54.43 | 0.054127 |
| momentum | 6 | 83/17 | -37.99552 | 15.439 | 1.3799552 | 0.0016505 | 0.0365649 / 0.0761202 / 0.0395176 | 78.31 | 79 | 40.51 | 50.60 | 50.63 | 0.090822 |
| momentum | 7 | 81/16 | -46.29782 | 18.070 | 1.4629782 | 0.00049439 | 0.0436525 / 0.0883171 / 0.0445888 | 76.54 | 77 | 40.26 | 50.62 | 50.65 | 0.086688 |
| momentum | 8 | 80/16 | -47.31176 | 19.273 | 1.4731176 | 0.0011373 | 0.0458284 / 0.0958661 / 0.0517143 | 83.75 | 76 | 38.16 | 45.00 | 53.95 | 0.0077103 |
| momentum | 9 | 81/16 | -54.35393 | 21.365 | 1.5435393 | 0.0008846 | 0.0507987 / 0.106119 / 0.0567033 | 86.42 | 77 | 37.66 | 43.21 | 55.84 | 0.0017639 |
| momentum | 10 | 81/16 | -55.36266 | 23.002 | 1.5536266 | 0.0013482 | 0.0578281 / 0.11549 / 0.0593613 | 83.95 | 77 | 36.36 | 49.38 | 50.65 | 0.016131 |
| momentum | 11 | 79/15 | -62.17713 | 25.008 | 1.6217713 | 0.0011709 | 0.0622684 / 0.123228 / 0.0645587 | 82.28 | 75 | 38.67 | 50.63 | 52.00 | 0.027438 |
| momentum | 12 | 78/15 | -65.51531 | 25.487 | 1.6551531 | 0.00061475 | 0.0657501 / 0.123836 / 0.0661904 | 83.33 | 74 | 37.84 | 50.00 | 51.35 | 0.02646 |
| ridge | 1 | 86/18 | -10.35701 | 3.961 | 1.1035701 | 0.036789 | 0.0117363 / 0.0207411 / 0.0123596 | 65.12 | 86 | 50.00 | 43.02 | 56.98 | 0.19327 |
| ridge | 2 | 86/18 | -5.869091 | 6.385 | 1.0586909 | 0.244 | 0.0131077 / 0.0362749 / 0.0173653 | 65.12 | 86 | 50.00 | 45.35 | 54.65 | 0.38876 |
| ridge | 3 | 84/17 | -5.096216 | 7.959 | 1.0509622 | 0.31674 | 0.0171634 / 0.0500099 / 0.0210502 | 84.52 | 84 | 48.81 | 41.67 | 58.33 | 0.096306 |
| ridge | 4 | 83/17 | -3.678433 | 9.293 | 1.0367843 | 0.47302 | 0.0167694 / 0.0526739 / 0.0250116 | 85.54 | 83 | 53.01 | 49.40 | 50.60 | 0.74214 |
| ridge | 5 | 83/17 | -0.7608414 | 9.898 | 1.0076084 | 0.90541 | 0.0219504 / 0.0544422 / 0.0284365 | 87.95 | 83 | 53.01 | 45.78 | 54.22 | 0.82665 |
| ridge | 6 | 83/17 | 0.1045837 | 11.258 | 0.99895416 | 0.98874 | 0.0238688 / 0.0747085 / 0.0322289 | 84.34 | 83 | 54.22 | 50.60 | 50.60 | 0.58337 |
| ridge | 7 | 81/16 | 1.495045 | 12.187 | 0.98504955 | 0.8613 | 0.0291172 / 0.0687682 / 0.0448572 | 82.72 | 81 | 56.79 | 50.62 | 50.62 | 0.31728 |
| ridge | 8 | 80/16 | -0.3477215 | 13.263 | 1.0034772 | 0.97375 | 0.0280312 / 0.086501 / 0.0481267 | 90.00 | 80 | 55.00 | 45.00 | 55.00 | 1 |
| ridge | 9 | 81/16 | -2.376063 | 14.336 | 1.0237606 | 0.84236 | 0.029768 / 0.0967152 / 0.0579807 | 88.89 | 81 | 55.56 | 43.21 | 56.79 | 0.8235 |
| ridge | 10 | 81/16 | -0.7871165 | 14.993 | 1.0078712 | 0.94838 | 0.0340573 / 0.109462 / 0.0595164 | 85.19 | 81 | 58.02 | 49.38 | 50.62 | 0.22136 |
| ridge | 11 | 79/15 | 0.2893504 | 15.441 | 0.9971065 | 0.98226 | 0.0394954 / 0.108772 / 0.0599881 | 81.01 | 79 | 63.29 | 50.63 | 50.63 | 0.024704 |
| ridge | 12 | 78/15 | -2.261209 | 15.738 | 1.0226121 | 0.86753 | 0.0479906 / 0.108791 / 0.0658258 | 66.67 | 78 | 57.69 | 50.00 | 50.00 | 0.21268 |
| ridge_arrivals | 1 | 86/18 | -10.47271 | 3.964 | 1.1047271 | 0.036883 | 0.0119427 / 0.0208886 / 0.0123565 | 65.12 | 86 | 50.00 | 43.02 | 56.98 | 0.19327 |
| ridge_arrivals | 2 | 86/18 | -6.091947 | 6.395 | 1.0609195 | 0.23457 | 0.0132568 / 0.036671 / 0.0175558 | 63.95 | 86 | 50.00 | 45.35 | 54.65 | 0.38876 |
| ridge_arrivals | 3 | 84/17 | -4.959386 | 7.951 | 1.0495939 | 0.3263 | 0.0172751 / 0.0487168 / 0.0209868 | 80.95 | 84 | 48.81 | 41.67 | 58.33 | 0.096306 |
| ridge_arrivals | 4 | 83/17 | -3.549414 | 9.282 | 1.0354941 | 0.48832 | 0.016723 / 0.0522662 / 0.024938 | 84.34 | 83 | 53.01 | 49.40 | 50.60 | 0.74214 |
| ridge_arrivals | 5 | 83/17 | -0.5779076 | 9.882 | 1.0057791 | 0.92803 | 0.0218472 / 0.0546213 / 0.0284655 | 86.75 | 83 | 53.01 | 45.78 | 54.22 | 0.82665 |
| ridge_arrivals | 6 | 83/17 | 0.3476817 | 11.233 | 0.99652318 | 0.96223 | 0.0238467 / 0.0729155 / 0.0321913 | 85.54 | 83 | 54.22 | 50.60 | 50.60 | 0.58337 |
| ridge_arrivals | 7 | 81/16 | 1.771391 | 12.154 | 0.98228609 | 0.83491 | 0.0290044 / 0.0689898 / 0.0449042 | 81.48 | 81 | 56.79 | 50.62 | 50.62 | 0.31728 |
| ridge_arrivals | 8 | 80/16 | -0.066995 | 13.231 | 1.00067 | 0.99492 | 0.0278955 / 0.0883975 / 0.0483621 | 91.25 | 80 | 55.00 | 45.00 | 55.00 | 1 |
| ridge_arrivals | 9 | 81/16 | -2.153208 | 14.310 | 1.0215321 | 0.85643 | 0.0297547 / 0.0991796 / 0.0582601 | 88.89 | 81 | 55.56 | 43.21 | 56.79 | 0.8235 |
| ridge_arrivals | 10 | 81/16 | -0.6768061 | 14.980 | 1.0067681 | 0.95549 | 0.0335972 / 0.110578 / 0.0598113 | 85.19 | 81 | 58.02 | 49.38 | 50.62 | 0.22136 |
| ridge_arrivals | 11 | 79/15 | 0.2888033 | 15.444 | 0.99711197 | 0.98226 | 0.0394886 / 0.110764 / 0.059999 | 81.01 | 79 | 63.29 | 50.63 | 50.63 | 0.024704 |
| ridge_arrivals | 12 | 78/15 | -2.324473 | 15.744 | 1.0232447 | 0.86368 | 0.0481207 / 0.109325 / 0.0659531 | 66.67 | 78 | 56.41 | 50.00 | 50.00 | 0.30817 |
| seasonal_naive | 1 | 86/18 | -900.7255 | 37.034 | 10.007255 | 7.1931e-20 | 0.290511 / 0.292549 / 0.108945 | 30.23 | 83 | 51.81 | 43.02 | 55.42 | 0.50999 |
| seasonal_naive | 2 | 86/18 | -500.1558 | 37.424 | 6.0015576 | 4.0565e-13 | 0.300439 / 0.327358 / 0.106264 | 29.07 | 83 | 44.58 | 45.35 | 54.22 | 0.097863 |
| seasonal_naive | 3 | 84/17 | -383.369 | 37.258 | 4.8336895 | 2.2682e-10 | 0.301076 / 0.349659 / 0.107385 | 29.76 | 81 | 49.38 | 41.67 | 58.02 | 0.1166 |
| seasonal_naive | 4 | 83/17 | -300.2807 | 36.557 | 4.0028065 | 1.6011e-08 | 0.329651 / 0.336101 / 0.106718 | 26.51 | 79 | 48.10 | 49.40 | 50.63 | 0.65492 |
| seasonal_naive | 5 | 83/17 | -269.0567 | 36.304 | 3.6905668 | 6.4465e-08 | 0.312782 / 0.310288 / 0.109667 | 26.51 | 80 | 52.50 | 45.78 | 52.50 | 1 |
| seasonal_naive | 6 | 83/17 | -224.1124 | 36.687 | 3.2411238 | 5.9482e-07 | 0.329839 / 0.328937 / 0.107541 | 27.71 | 80 | 53.75 | 50.60 | 52.50 | 0.91096 |
| seasonal_naive | 7 | 81/16 | -193.582 | 36.251 | 2.9358204 | 4.5158e-06 | 0.325049 / 0.353898 / 0.108158 | 28.40 | 78 | 52.56 | 50.62 | 52.56 | 1 |
| seasonal_naive | 8 | 80/16 | -164.8604 | 34.834 | 2.6486039 | 3.0424e-05 | 0.340126 / 0.337665 / 0.107283 | 25.00 | 76 | 48.68 | 45.00 | 52.63 | 0.49354 |
| seasonal_naive | 9 | 81/16 | -152.3038 | 34.750 | 2.5230383 | 3.1794e-05 | 0.320737 / 0.337686 / 0.110161 | 24.69 | 78 | 48.72 | 43.21 | 55.13 | 0.25755 |
| seasonal_naive | 10 | 81/16 | -141.3337 | 35.148 | 2.4133373 | 8.8839e-05 | 0.338308 / 0.343697 / 0.108865 | 25.93 | 78 | 44.87 | 49.38 | 51.28 | 0.26018 |
| seasonal_naive | 11 | 79/15 | -129.8941 | 34.513 | 2.2989407 | 0.00030689 | 0.337106 / 0.359543 / 0.108971 | 25.32 | 76 | 46.05 | 50.63 | 52.63 | 0.25346 |
| seasonal_naive | 12 | 78/15 | -125.2975 | 34.017 | 2.2529748 | 0.00085056 | 0.341249 / 0.344655 / 0.10848 | 24.36 | 74 | 50.00 | 50.00 | 52.70 | 0.64376 |
| theta | 1 | 86/18 | -0.7461168 | 3.632 | 1.0074612 | 0.12524 | 0.0081217 / 0.0199379 / 0.0108509 | 79.07 | 86 | 45.35 | 43.02 | 56.98 | 0.037896 |
| theta | 2 | 86/18 | -0.8098228 | 6.051 | 1.0080982 | 0.13221 | 0.0145538 / 0.0335882 / 0.0163728 | 59.30 | 86 | 43.02 | 45.35 | 54.65 | 0.03898 |
| theta | 3 | 84/17 | -1.366056 | 7.540 | 1.0136606 | 0.033096 | 0.0182641 / 0.0408819 / 0.0208821 | 71.43 | 84 | 42.86 | 41.67 | 58.33 | 0.005356 |
| theta | 4 | 83/17 | -0.5497517 | 8.810 | 1.0054975 | 0.3582 | 0.0168672 / 0.0534757 / 0.0266684 | 86.75 | 83 | 50.60 | 49.40 | 50.60 | 1 |
| theta | 5 | 83/17 | -1.048003 | 9.641 | 1.01048 | 0.11289 | 0.0202925 / 0.0584207 / 0.0297679 | 83.13 | 83 | 46.99 | 45.78 | 54.22 | 0.18835 |
| theta | 6 | 83/17 | -0.8479257 | 11.007 | 1.0084793 | 0.3075 | 0.0229885 / 0.0705685 / 0.0290776 | 72.29 | 83 | 50.60 | 50.60 | 50.60 | 1 |
| theta | 7 | 81/16 | -0.7096218 | 11.999 | 1.0070962 | 0.41946 | 0.0291135 / 0.0719995 / 0.0357385 | 71.60 | 81 | 50.62 | 50.62 | 50.62 | 1 |
| theta | 8 | 80/16 | -1.208813 | 12.755 | 1.0120881 | 0.24896 | 0.0258065 / 0.0737064 / 0.0421336 | 82.50 | 80 | 45.00 | 45.00 | 55.00 | 0.091247 |
| theta | 9 | 81/16 | -2.051805 | 13.553 | 1.0205181 | 0.14154 | 0.0304126 / 0.0758406 / 0.0493313 | 77.78 | 81 | 43.21 | 43.21 | 56.79 | 0.017953 |
| theta | 10 | 81/16 | -1.377051 | 14.252 | 1.0137705 | 0.34303 | 0.0343796 / 0.0796467 / 0.0481229 | 77.78 | 81 | 49.38 | 49.38 | 50.62 | 0.82533 |
| theta | 11 | 79/15 | -1.382837 | 14.740 | 1.0138284 | 0.37639 | 0.0375214 / 0.0833625 / 0.0468254 | 75.95 | 79 | 50.63 | 50.63 | 50.63 | 1 |
| theta | 12 | 78/15 | -1.66305 | 14.630 | 1.0166305 | 0.3797 | 0.0426642 / 0.0833379 / 0.0496866 | 65.38 | 78 | 50.00 | 50.00 | 50.00 | 1 |

## Interval diagnostics

Each row shows both windows. The counts are interval cases / calibration errors / test fallbacks.
B2 repeats the same naive points under two band methods. Native LightGBM repeats the
`lgbm_quantile` point, direction and comparator metrics from the main tables and derives the
quantiles directly from its quantile regressions. The native rows have no split calibration or
fallback counts. These diagnostics did not feed the saved headline. [B2 metrics](../results/calibration_comparison.csv) ·
[LightGBM metrics](../results/metrics/b286ac1eb25a45119b18188454f20b6d.csv)

| Method | h | Recent n/cal/fallback | Recent cov. % | Recent pinball q10 / q50 / q90 | Long n/cal/fallback | Long cov. % | Long pinball q10 / q50 / q90 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B2 original | 1 | 39/38/0 | 92.31 | 0.00572438 / 0.0143457 / 0.00798194 | 86/18/0 | 80.23 | 0.00813004 / 0.0201261 / 0.0111146 |
| B2 original | 2 | 39/37/0 | 87.18 | 0.00847713 / 0.0198354 / 0.00963636 | 86/18/0 | 59.30 | 0.014728 / 0.0338211 / 0.0162874 |
| B2 original | 3 | 39/37/0 | 97.44 | 0.0109673 / 0.0225168 / 0.0146076 | 84/17/0 | 70.24 | 0.0183599 / 0.0415372 / 0.021112 |
| B2 original | 4 | 39/37/0 | 89.74 | 0.0146842 / 0.0344815 / 0.0171217 | 83/17/0 | 85.54 | 0.016609 / 0.0554717 / 0.0270936 |
| B2 original | 5 | 38/36/0 | 92.11 | 0.0189635 / 0.0396684 / 0.0206901 | 83/17/0 | 81.93 | 0.0201177 / 0.0589412 / 0.0301168 |
| B2 original | 6 | 38/35/0 | 86.84 | 0.0166695 / 0.0422918 / 0.0213675 | 83/17/0 | 73.49 | 0.0232113 / 0.0717639 / 0.0292785 |
| B2 original | 7 | 38/35/0 | 94.74 | 0.0195241 / 0.0431159 / 0.0274288 | 81/16/0 | 70.37 | 0.0296028 / 0.0742134 / 0.0357782 |
| B2 original | 8 | 38/36/0 | 92.11 | 0.0229302 / 0.0557946 / 0.0303289 | 80/16/0 | 80.00 | 0.0257412 / 0.0742257 / 0.0427498 |
| B2 original | 9 | 37/35/0 | 89.19 | 0.0291833 / 0.0598092 / 0.0291159 | 81/16/0 | 76.54 | 0.0312767 / 0.0762954 / 0.049847 |
| B2 original | 10 | 37/34/0 | 94.59 | 0.0249126 / 0.0618586 / 0.0348624 | 81/16/0 | 72.84 | 0.035388 / 0.080151 / 0.0485723 |
| B2 original | 11 | 37/34/0 | 91.89 | 0.0272066 / 0.0618102 / 0.0324748 | 79/15/0 | 73.42 | 0.0385689 / 0.0840267 / 0.0469443 |
| B2 original | 12 | 37/35/0 | 94.59 | 0.028641 / 0.0747014 / 0.0341286 | 78/15/0 | 58.97 | 0.0465408 / 0.0839015 / 0.0501845 |
| B2 scaled | 1 | 39/35/0 | 84.62 | 0.00681598 / 0.0137619 / 0.00591421 | 86/18/4 | 63.95 | 0.0087642 / 0.0192496 / 0.011199 |
| B2 scaled | 2 | 39/34/0 | 79.49 | 0.00856714 / 0.0195564 / 0.00885896 | 86/18/4 | 58.14 | 0.0128993 / 0.0333794 / 0.0182852 |
| B2 scaled | 3 | 39/34/0 | 84.62 | 0.00931727 / 0.0226953 / 0.0164855 | 84/17/4 | 65.48 | 0.0185134 / 0.0398999 / 0.0237343 |
| B2 scaled | 4 | 39/34/0 | 87.18 | 0.0159349 / 0.0350962 / 0.0172043 | 83/17/4 | 62.65 | 0.0219888 / 0.0493093 / 0.0279241 |
| B2 scaled | 5 | 38/33/0 | 86.84 | 0.0177996 / 0.0395909 / 0.0207922 | 83/17/4 | 65.06 | 0.0217581 / 0.0556051 / 0.0292696 |
| B2 scaled | 6 | 38/32/0 | 81.58 | 0.0185192 / 0.0440333 / 0.0234362 | 83/17/4 | 62.65 | 0.0286711 / 0.0637353 / 0.0298306 |
| B2 scaled | 7 | 38/32/0 | 84.21 | 0.0187253 / 0.0426301 / 0.0272861 | 81/16/4 | 61.73 | 0.0340704 / 0.0657926 / 0.0422956 |
| B2 scaled | 8 | 38/33/0 | 84.21 | 0.0226529 / 0.0556821 / 0.0273874 | 80/16/4 | 65.00 | 0.0317111 / 0.0735533 / 0.0461336 |
| B2 scaled | 9 | 37/32/0 | 83.78 | 0.0253023 / 0.0589466 / 0.0321642 | 81/16/4 | 61.73 | 0.0376692 / 0.0792281 / 0.0531054 |
| B2 scaled | 10 | 37/31/0 | 91.89 | 0.0260414 / 0.0614238 / 0.03995 | 81/16/4 | 61.73 | 0.0433348 / 0.0884836 / 0.053181 |
| B2 scaled | 11 | 37/31/0 | 89.19 | 0.0244497 / 0.05663 / 0.0385759 | 79/15/4 | 63.29 | 0.0470573 / 0.0872985 / 0.0688176 |
| B2 scaled | 12 | 37/32/0 | 89.19 | 0.0273821 / 0.0731432 / 0.0357449 | 78/15/4 | 53.85 | 0.0532869 / 0.090345 / 0.080679 |
| LightGBM native | 1 | 39/—/— | 87.18 | 0.00500654 / 0.0147167 / 0.00702059 | 86/—/— | 76.74 | 0.0066164 / 0.0191164 / 0.0105638 |
| LightGBM native | 2 | 39/—/— | 84.62 | 0.00805203 / 0.0210129 / 0.0107661 | 86/—/— | 69.77 | 0.0118107 / 0.0313119 / 0.0162795 |
| LightGBM native | 3 | 39/—/— | 87.18 | 0.0105824 / 0.0260829 / 0.0150504 | 84/—/— | 75.00 | 0.0147716 / 0.0377012 / 0.0215591 |
| LightGBM native | 4 | 39/—/— | 84.62 | 0.0131097 / 0.0370504 / 0.0188533 | 83/—/— | 68.67 | 0.0170849 / 0.0461078 / 0.0273143 |
| LightGBM native | 5 | 38/—/— | 89.47 | 0.0144132 / 0.0396493 / 0.0212011 | 83/—/— | 73.49 | 0.0189002 / 0.0484113 / 0.0297387 |
| LightGBM native | 6 | 38/—/— | 84.21 | 0.0159895 / 0.0448652 / 0.0258531 | 83/—/— | 71.08 | 0.0220478 / 0.0559802 / 0.0300655 |
| LightGBM native | 7 | 38/—/— | 86.84 | 0.0147514 / 0.0504748 / 0.0284996 | 81/—/— | 71.60 | 0.0242491 / 0.0594082 / 0.0322969 |
| LightGBM native | 8 | 38/—/— | 89.47 | 0.0188283 / 0.0594401 / 0.0313481 | 80/—/— | 71.25 | 0.0263008 / 0.0659918 / 0.0379935 |
| LightGBM native | 9 | 37/—/— | 81.08 | 0.0236649 / 0.061147 / 0.0376916 | 81/—/— | 72.84 | 0.0275732 / 0.071411 / 0.0428274 |
| LightGBM native | 10 | 37/—/— | 78.38 | 0.0223473 / 0.0624129 / 0.0391123 | 81/—/— | 72.84 | 0.0277902 / 0.0750363 / 0.0433184 |
| LightGBM native | 11 | 37/—/— | 81.08 | 0.0219113 / 0.0653121 / 0.0403934 | 79/—/— | 73.42 | 0.0329377 / 0.0772699 / 0.0481559 |
| LightGBM native | 12 | 37/—/— | 81.08 | 0.0255877 / 0.071374 / 0.0454716 | 78/—/— | 74.36 | 0.0305376 / 0.0778697 / 0.0488608 |
