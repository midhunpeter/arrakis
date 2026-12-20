# Codex prompts for extending the prototype

Milestone names (M0-M9) match `docs/PLAN.md`. Each prompt is self-contained and meant to be pasted as-is.
`AGENTS.md` at the repo root already carries the standing rules, so the prompts only add the task.

## How to use these

- Run them **in order**, one per Codex task/session. Review the diff and the test output before moving on.
- Prompts marked **[needs you]** require something only you can provide (saved web pages, API keys, a decision).
- After any refactor, the pipeline must still reproduce `docs/baseline/*.csv`. If numbers move, Codex must explain why.
- Reviewing leakage by hand matters more than any other review: tests catch it least reliably.
- If Codex proposes changing the evaluation windows, metrics or the promotion gate, say no unless you decided it.

---

## P0. Orient and verify (read-only)

```
Read AGENTS.md, README.md and docs/PLAN.md, then read every file under cardamom/ and tests/.
Do NOT change any files in this task.

1. Set up a virtualenv, install requirements.txt and requirements-dev.txt, run `python -m pytest -q`
   and `python -m cardamom.pipeline`. Report exact outputs and timings.
2. Compare data/processed/weekly.csv and artifacts/{metrics,forecast}.csv with docs/baseline/*.csv and
   tell me whether they match.
3. List: (a) anything in the code that contradicts docs/PLAN.md, (b) any possible data leakage you can
   find in features.py, models.py or backtest.py, (c) the 5 riskiest places for bugs.
4. Propose, but do not implement, a task order for M0 and M1.
```

## P1. Repo hardening and structure (M0)

```
Implement milestone M0 from docs/PLAN.md.

- Migrate to uv with a pyproject.toml (Python 3.12). Keep requirements*.txt only if uv cannot replace them.
- Move to a src layout and the subpackage layout in the plan: src/cardamom/{ingest,data,features,models,eval}/.
  Map the current files: ingest.py -> ingest/parse.py, data.py -> data/{clean,weekly}.py,
  backtest.py -> eval/{backtest,metrics,intervals}.py, models.py -> models/{base,baselines,ml,foundation,registry}.py.
  Keep public function names and behaviour unchanged.
- Add ruff (lint + format) config and a GitHub Actions workflow running ruff and pytest on push/PR.
- Update AGENTS.md commands to the uv versions.

Acceptance:
- `uv run pytest -q` and `uv run ruff check .` pass; CI workflow file is valid.
- `uv run python -m cardamom.pipeline` reproduces docs/baseline/{weekly,metrics,forecast}.csv to within 1e-9.
- No behaviour changes: show the diff summary and the comparison output.
```

## P2. Data layer: validation and quality report (M1)

```
Implement the rest of M1.

1. Add pandera schemas for three layers: raw parsed auctions, clean auctions, weekly series. Validate at each
   boundary in the pipeline (column types, non-negative quantities, price_avg > 0 where valid, weekly index
   regular and ending on Sunday, imputed flag boolean).
2. Add cardamom/data/quality.py producing a data-quality report (a dict plus a CSV in artifacts/) with:
   exact duplicates removed, rows with price_min == 0 or missing, rows with qty_sold > qty_arrived,
   rows repaired by ingest (use ingest.parse_export's repair list), imputed weeks with their date ranges,
   auctioneers with first/last date and row count, the date of the last complete week.
3. Auctioneer labels: move SHORT_NAMES into a small CSV (data/reference/auctioneers.csv). Unknown auctioneers
   must fall back to their raw name AND be listed in the quality report as "unmapped".
4. Tests for every cleaning rule and for each schema failing on a deliberately bad frame.

Do not change cleaning behaviour; the weekly output must stay identical to docs/baseline/weekly.csv.
```

## P3. Incremental ingestion (M2) **[needs you]**

Before this prompt: open the price page in your browser, save page 1 and page 2 as HTML
(`File > Save Page As > Webpage, HTML only`) into `tests/fixtures/`, and save the network request you
originally captured (cURL or HAR) as `tests/fixtures/export_request.txt` with any cookies/tokens removed.

```
Implement M2: incremental ingestion.

Context: the source site lists auctions newest-first across ~594 pages of 10 rows, and has an "export"
that returns the full history as a data-URI HTML table (see cardamom/ingest.py and data/raw/).

1. Create cardamom/ingest/fetch.py that discovers new auction rows by reading the first pages only and
   stopping when it reaches rows already in the raw store. Use the saved fixtures in tests/fixtures/ to
   write and test the HTML parser; do not hit the live site in tests.
2. Raw store: append-only Parquet under data/raw/store/, keyed by (date, auctioneer, and the full numeric tuple).
   Re-running must add zero duplicate rows. Keep the original data/raw/*.datauri.txt untouched as the seed.
3. Politeness and safety: a 1-2 second delay between requests, a descriptive User-Agent, retry with backoff,
   a hard cap on pages per run, and a clear error (not silent partial data) if the page layout changes.
4. CLI: `python -m cardamom.ingest.fetch --max-pages 3`. A `--dry-run` flag prints what it would add.
5. Tests: parser on fixtures, idempotency (run twice), stop-at-known-row logic, layout-change error.

Do NOT run network requests while developing unless I explicitly ask. If a design choice depends on
the live site's behaviour, list the question for me instead of guessing.
```

## P4a. Dashboard: scaffold and overview page (M3)

```
Implement the first part of M3 with Streamlit + Plotly (add them to requirements; pin tested versions).

Create app/dashboard.py and app/pages/ with a multipage layout. Build the "Market overview" page from
data/processed/weekly.csv and daily.csv:
- KPI tiles: latest weekly price, 1w/4w/13w/52w % change, distance from 52-week high and low, percentile of the
  current price within full history, last week's sold quantity.
- Price chart: weekly price with 8- and 26-week moving averages, min-max band, linear/log toggle, date-range slider.
- Imputed weeks drawn visibly differently (e.g., dotted) with a legend entry.
- Sidebar shows "data through <date>" and the generation time from artifacts/meta.json.

Rules: all calculations in cardamom/analytics/*.py as pure functions with tests; app files contain layout only.
Add an AppTest-based smoke test (streamlit.testing.v1.AppTest) that loads each page without exceptions.
Include a README section on running it. Show me a screenshot description or the rendered figure's JSON summary.
```

## P4b. Dashboard: seasonality, volatility, supply

```
Add three dashboard pages, with the calculations in cardamom/analytics/ (pure functions + tests):

1. Seasonality: year-overlay lines (x = week of year), month-of-year heatmap of average price by year,
   and average deviation from the trailing 52-week mean by month. Note on the page that seasonality is weak
   relative to regime changes if that is what the data shows; compute it, don't assume.
2. Volatility: rolling 13-week volatility of weekly log returns, drawdown/rally episodes (peak-to-trough >= 25%),
   and a table of the 10 largest weekly moves.
3. Supply vs price: weekly quantity arrived and sold, sell-through ratio (sold / arrived), and a scatter of
   sell-through vs next-4-week price change with a rolling correlation line. Label it as descriptive, not causal.

Each page has a one-sentence "what this shows" caption. Handle imputed weeks explicitly (exclude from
correlations).
```

## P4c. Dashboard: auctioneers and data quality

```
Add two pages:

1. Auctioneers: for each auctioneer, average price premium/discount vs the same-day volume-weighted market
   price (only days with >= 3 auctioneers), volume share by year (stacked area), and entry/exit timeline.
   Use the label mapping in data/reference/auctioneers.csv.
2. Data quality: render artifacts/data_quality.csv (from the quality report) with filters, plus the list of
   imputed weeks and the number of repaired source values.

Tests for the premium calculation using a tiny synthetic frame with a known answer.
```

## P5. Evaluation harness hardening (M4)

```
Harden the evaluation harness. Keep the current numbers reproducible via a config flag `legacy=True`.

1. Add metrics in eval/metrics.py: MASE vs naive, pinball loss for quantile forecasts (0.1, 0.5, 0.9),
   interval coverage, and directional accuracy WITH the base rate and a two-sided binomial test p-value.
2. Add a Diebold-Mariano test vs naive per horizon using the Harvey-Leybourne-Newbold small-sample correction
   and a Newey-West variance with lag h-1 (overlapping forecast errors). Implement it in numpy/scipy; unit-test
   it against a hand-computed small example.
3. Add a seasonal-naive baseline (same week last year) and a "momentum" baseline (sign of the last 13-week change).
4. Support two named backtest windows in config: "recent_3y" (current default) and "since_2020", and report both.
5. Write results to results/metrics/<run_id>.csv plus results/trials.csv appending one row per (model, config)
   evaluated, so we can count how many comparisons were tried.
6. Tests: the existing leakage tests still pass; add one proving metrics use only rows whose target week is not imputed.

Do not change model code in this task.
```

## P6a. Model bake-off: statistical models

```
Add ETS, ARIMA and Theta from the statsforecast package as forecasters implementing predict_path, fitted on
log price. Register them as "ets", "arima", "theta". Weekly seasonality period is 52; if a model cannot use it
with this sample size, say so and use no seasonality rather than forcing it.

Evaluate with the existing harness on both backtest windows and add the rows to the metrics table.
Choose any hyperparameters using data before 2023-01-01 only; the final test period must not influence choices.
Record every configuration tried in results/trials.csv. Report skill vs naive by horizon in a table in your reply.
```

## P6b. Model bake-off: LightGBM and features

```
Add a LightGBM direct multi-horizon forecaster ("lgbm") and a quantile variant that predicts the 10th, 50th and
90th percentile of the log change. Reuse features.py; extend it only with features that have a leakage test.
Tune with time-series cross-validation restricted to data before 2023-01-01. Keep the number of tried
configurations small (<= 20) and log them in results/trials.csv.

Report skill vs naive, pinball loss and coverage by horizon for both backtest windows. If LightGBM does not beat
naive, say so plainly; do not keep adding complexity to force a win.
```

## P6c. Model bake-off: Chronos-Bolt foundation model **[needs you]**

Before this prompt (in your activated venv):

1. `pip install torch chronos-forecasting`
2. Download the weights yourself (Codex's sandbox often has no internet):
   ```bash
   python - <<'PY'
   from huggingface_hub import snapshot_download
   print(snapshot_download("amazon/chronos-bolt-small", local_dir="models_cache/chronos-bolt-small"))
   PY
   echo "models_cache/" >> .gitignore
   ```
3. Smoke-test the prototype adapter (it has never been run by its author):
   ```bash
   python - <<'PY'
   import pandas as pd
   from cardamom.models import Chronos
   w = pd.read_csv("data/processed/weekly.csv", index_col=0, parse_dates=True)
   print(Chronos(model_id="models_cache/chronos-bolt-small").predict_path(w, 12).round(3))
   PY
   ```
   Expect 12 numbers and no traceback. If it fails, fix that first (or ask Claude/Codex about the error)
   before using the prompt below.

```
Make the Chronos adapter in src/cardamom/models/foundation.py production-ready.

Prerequisite check first: confirm the P5 evaluation harness exists (backtest windows "recent_3y" and "since_2020"
in config.BACKTEST_WINDOWS, the Diebold-Mariano test in eval/metrics.py, results/trials.csv). If anything is
missing or named differently, STOP and tell me; do not build it here.

Environment
- Run everything with `uv run`. torch and chronos-forecasting 3.0.0 are installed; the weights are saved at
  models_cache/chronos-bolt-small (gitignored). Do NOT download anything and do not use the network. Load from that
  local path; set HF_HUB_OFFLINE=1 when loading.
- The model path lives in config and is resolved relative to the repo root, not the current directory.
- chronos 3.0 takes `inputs=` (not `context=`) in predict_quantiles and `dtype=` (not `torch_dtype=`) in
  from_pretrained. Both are already fixed in foundation.py; keep them.
- src/cardamom/eval/intervals.py already exists; do not modify it. Only make the Chronos quantile output compatible
  with it.

Implementation
- Zero-shot on log price, quantiles 0.1 / 0.5 / 0.9. predict_path returns the median path as cumulative log change
  from the last observed week (same contract as every other model). Add predict_quantile_paths(weekly, horizon)
  returning an array of shape (horizon, 3) in the same log-change units, for the interval code later.
- The context passed to the model is the history up to the forecast origin only, nothing else.
- Keep torch and chronos imports lazy. Move torch and chronos-forecasting into an optional dependency group
  (e.g. "foundation") so CI and a plain `uv sync` do not install them. Do not otherwise change dependencies or uv.lock.

Tests (no weights, no network)
- Mocked-pipeline test: the context passed has exactly len(history) values equal to the log prices of the history;
  returned path and quantile shapes are right; changing only future prices does not change the output.
- Test that the model-path config resolves from the repo root.
- Tests that need torch/chronos must skip cleanly when the optional group is not installed.

Evaluation
- Add scripts/eval_chronos.py that runs the real model through the existing harness on both windows, exactly like the
  other models, appends rows to the metrics results, and appends ONE row per evaluated configuration to
  results/trials.csv.
- Use chronos-bolt-small only. No tuning, no trying other model sizes or settings.
- Determinism check: run the model twice on the same input and confirm identical output. This check must not add
  rows to trials.csv.
- Report the wall-clock time of the full evaluation.
- Report: skill vs naive by horizon on both windows, DM p-values, pinball loss. If it does not beat naive at any
  horizon, say so plainly; do not search for a setting that makes it look better.

If the model fails to load or anything needs network access, stop and tell me; do not work around it.
Before finishing, show `uv run pytest -q`, `uv run ruff check .`, and the git diff summary.
```

## P6d. Bake-off report

```
Write docs/MODEL_REPORT.md from results/ only (no new modelling): a table of skill vs naive, pinball loss and
DM p-values by model and horizon for both windows; the count of configurations tried (from trials.csv);
which models pass the promotion gate in docs/PLAN.md section 6 at which horizons; and a short plain-language
conclusion. If nothing passes, the conclusion must say so.
```

## P7. Probabilistic outputs, promotion gate, forecast page (M6)

```
Implement M6.

1. eval/intervals.py: split-conformal (or empirical-residual) 80% intervals per model and horizon, using
   residuals from a calibration window that is strictly before the test window. Add a calibration check
   reporting empirical coverage on the test window.
2. eval/gate.py: a function that returns, per model and horizon, PASS/FAIL against the promotion gate in
   docs/PLAN.md (positive skill vs naive on both windows, DM test significance or consistent positive skill,
   coverage within 5 points of nominal). Unit-test with synthetic metrics tables.
3. Forecast page: history plus forecast fan chart for the selected horizon, P(price up) with its uncertainty,
   a per-horizon status badge ("model beats naive" or "no demonstrated edge, showing naive + risk band"),
   and a model-comparison table. The headline chart must use the best PASSING model or naive with bands.
4. Add a visible "How to read this" note explaining bands are historical error ranges, not guarantees.
```

## P8. Exogenous drivers (M7) **[needs you]**

Before this prompt: put the external series you want to test in `data/external/`, one CSV per series with
two columns, `date,value` (ISO dates, daily or weekly). Candidates: Idukki/Kerala rainfall, USD/INR exchange
rate, export/import statistics. Add a short `data/external/README.md` noting each file's source and how soon
after the date it is normally published (this sets the lag Codex must apply). Start with one or two series.
Nothing here is guaranteed to help; the ablation in this prompt decides.

```
Build a plug-in loader interface cardamom/exog/base.py (`load() -> weekly pandas Series/DataFrame indexed by
week end Sunday, with a documented publication lag`). Implement loaders for the files I put in data/external/
(I will supply: Kerala/Idukki rainfall, USD/INR, and any export statistics as CSVs; ask me for the exact
format if unclear). Add a festival/demand calendar feature set generated in code.

Rules: every external feature must be lagged by at least its publication delay so it is known at week t;
add a leakage test per loader. Create an ablation script that runs the best model with and without each
feature group on both backtest windows and writes results/ablation.csv with a keep/drop recommendation
(keep only if skill improves on both windows). Do not scrape any external site without asking me first.
```

## P9. Automation, alerts and digest (M8)

```
Implement M8:
- GitHub Actions: daily ingest (cron) and weekly forecast refresh; commit refreshed artifacts to a `data` branch
  or upload as a release artifact (propose which and why, then implement my choice). Failures must notify me.
- Alerts: a rule file (YAML) with rules like "weekly price change > 8%", "price crosses the 90th historical
  percentile", "13-week volatility above its 80th percentile"; a job evaluates them on the latest week and
  emits a short text message. Support a dry-run that prints instead of sending.
- Weekly digest: generate a plain-text/Markdown summary from artifacts only (latest price, changes, supply,
  risk band, model status badge). No LLM in this task.
- Tests with frozen data for every rule and for the digest text.
```

---

## Review prompts (use at any milestone)

### R1. Leakage audit

```
Audit this repository for look-ahead leakage. For every feature, model and metric, state the latest data
timestamp it can touch relative to the forecast origin, and show the line of code that guarantees it.
Then write tests that would fail if you modified only future data. Report anything you could not verify.
```

### R2. Red-team the evaluation

```
Act as a skeptical reviewer of our backtest. Look for: selection bias from trying many models, tuning on the
test window, overlapping-window overstatement of significance, imputed weeks leaking into targets, survivorship
in the auctioneer set, and metrics that flatter a model (e.g. directional accuracy when most moves are up).
For each issue: severity, evidence in the code or results, and a concrete fix. Do not change code.
```

### R3. Docs sync

```
Compare README.md, AGENTS.md and docs/PLAN.md with the code as it exists now. List every statement that is
out of date or wrong, then fix the docs (not the code). Update the baseline numbers only if they were
intentionally changed and explain why.
```

---

## Appendix: known limitations of the prototype (so Codex doesn't rediscover them)

- Intervals and P(up) come from about 39 backtest residuals per horizon (overlapping windows), so they are rough;
  the same backtest is used to evaluate, so coverage is optimistic. P7 fixes this properly.
- No significance tests yet; directional accuracy is reported next to the base up-rate but not tested (P5).
- Hyperparameters are untuned defaults (ridge alpha 30; GBM depth 3, 120 iterations, learning rate 0.05).
- GBM trains one model per horizon per origin (12 fits x 39 origins), which dominates runtime (~45 s total).
- Features are price/volume/calendar only; no external drivers (P8).
- The ensemble's headline forecast (roughly +20% at 10 weeks in the baseline run) came from models with negative
  skill vs naive. It must not be presented as a signal; this is exactly what the promotion gate (P7) prevents.
- The weekly index ignores quality/grade (not in the data) and treats all auctioneers equally by volume.
- 15 weeks in 2020 and 2021 are interpolated; the series before 2015-10 is excluded because of multi-month gaps.
- Auctioneer short names are a hand-made map; new auctioneers fall back to raw names.
- The `chronos` adapter has never been executed. Tests were run through a minimal runner, not pytest.
- Progress output uses carriage returns, which looks noisy in CI logs.