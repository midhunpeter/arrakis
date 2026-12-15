# Cardamom Price Intelligence: Project Plan & Architecture

Prepared for Midhun Peter · Draft 1 · 14 Dec 2026 · Build assistant: Codex

## 1. What we are building, and an honest framing

**Goal:** a dashboard on small-cardamom auction price movement (Indian Spices Board data, 5,940 auction rows, Nov 2014 – Dec 2026) with a forward-looking price view.

**What a quick prototype taught us.** Before planning, I cleaned the data, built a weekly price index and ran a walk-forward backtest (models re-fit at each origin, scored only on data they had not seen). Findings that shape this plan:

- The series is **regime-driven**, not smoothly seasonal. Yearly average prices swung from about Rs 900/kg (2022) to about Rs 2,490/kg (2019, peak weekly \~4,170) and sit near Rs 2,700 now.
- On the last 3 years (39 origins, 1–12 weeks ahead), **no model beat the naive "price stays where it is" baseline**: Ridge, gradient boosting, drift and a Ridge+GBM ensemble all scored worse than naive at every horizon, and directional accuracy was roughly 40–60%, i.e. close to a coin flip.
- A longer 81-origin test (Aug 2020 onward) with lightly regularised Ridge came out **close to naive, not clearly better** (differences within a few percent, direction \~50–60% at longer horizons where up/down moves are themselves \~50/50).
- Caveat: these are small samples with overlapping windows, so they say "no evidence of skill yet", not "impossible".

**Implication for the plan.** Treat "predictive" as three separate products, in this order of confidence:

1. **Descriptive and diagnostic analytics** (what moved, when, who, how much supply): reliable, high value.
2. **Probabilistic risk bands** ("in 8 weeks, 80% of outcomes fall between X and Y"): achievable and honest even when the point forecast has no edge.
3. **Directional / point forecasts**: shipped only for horizons where a model **demonstrably beats the baseline** in the backtest. Otherwise the dashboard shows the baseline with bands and says so.

This protects you from a polished chart that is confidently wrong, which is the main risk in a project like this.

## 2. Brainstorm: ideas worth considering

### A. Descriptive and diagnostic analytics (core dashboard)

- Price index: volume-weighted weekly and monthly average, min–max band, 8/26/52-week moving averages, log-scale toggle.
- Change tiles: 1w / 4w / 13w / 52w change, distance from 52-week high/low, percentile of current price vs history.
- Seasonality: year-overlay lines, month-of-year heatmap, average deviation from trend by month.
- Volatility regimes: rolling volatility, drawdown/rally episodes, labelled events (2018 floods, 2020 lockdown gap, 2022 trough).
- Supply pressure: weekly arrivals and sold quantity vs price; sell-through ratio (sold ÷ arrived) as a demand signal.
- Auctioneer view: price premium/discount vs market per auctioneer, volume share, entries/exits over time (21 auctioneers, several started in 2024–25).
- Spread and dispersion: max–min spread per auction, cross-auctioneer dispersion as a stress indicator.
- Data-quality page: duplicates, zero or missing min prices, quantity typos, gap weeks.

### B. Forecasting approaches (all compared on one harness)

| Family | Examples | Role |
| --- | --- | --- |
| Baselines | Naive (last value), drift, seasonal naive | The bar to beat; always shown |
| Classical statistical | ETS, ARIMA, Theta (fast via Nixtla `statsforecast`) | Cheap, strong on trend/level series |
| ML, direct multi-horizon | Ridge, LightGBM on lag/momentum/volatility/supply features | Lets us add exogenous drivers |
| Pretrained foundation models (zero-shot) | Amazon Chronos-Bolt, Google TimesFM, Moirai | The "open-source AI model" option; no training, good sanity check |
| Probabilistic | Quantile regression, conformal prediction on residuals, quantile GBM | Honest bands, P(up) estimates |
| Regime models | Hidden Markov / Markov-switching on returns, change-point detection | Explain "which regime are we in"; may improve risk bands |
| Ensembles | Average or stacked of the above | Often steadier than any single model |

### C. Exogenous data to test (hypotheses, not promises)

Only the auction data is in hand. Signal for cardamom prices, if any exists, most plausibly lives outside price history. Each item below is a hypothesis to test by ablation (does adding it improve walk-forward error?):

- Kerala/Idukki rainfall and temperature (IMD or gridded reanalysis), lagged for crop response.
- Spices Board export/import statistics; Guatemala production and export commentary.
- Currency (USD/INR), Gulf-region demand indicators.
- Festival and demand calendar (Eid/Ramadan, Diwali, Onam, wedding season, Christmas).
- Auction arrivals and lot counts (already in the data; the prototype uses a supply feature).
- Optional: news/commentary text features (only after the numeric pipeline is solid).

### D. Decision-support products (what makes it useful, not just pretty)

- **Price alerts:** notify when price crosses a percentile, moves more than N% in a week, or volatility spikes.
- **Weekly digest** (email/WhatsApp/Telegram): what moved, supply, outlook band.
- **Sell/hold simulator:** backtest simple rules for a grower or trader (sell weekly vs hold to a seasonal window vs threshold) against actual history. Often more useful than a forecast.
- **Scenario view:** "if arrivals fall 20% as in past episodes, historical price response was ...".
- **Anomaly detector:** flag suspicious auction rows at ingestion (typos, outliers) before they reach models.
- **LLM layer (later, optional):** natural-language questions over the data and auto-written weekly commentary. Must be grounded in computed tables to avoid made-up numbers.

### E. Data operations

- Incremental daily ingestion (the site lists newest first, so only the first pages are needed each day).
- Raw data kept immutable; cleaned layers rebuilt reproducibly.
- Scheduled forecast refresh and a model-health/drift monitor.

## 3. Recommended scope

| Tier | Includes | Why |
| --- | --- | --- |
| **MVP (v0.1)** | Clean data layer, weekly index, descriptive dashboard (A), baseline + band forecast, backtest page | Delivers value regardless of model skill |
| **v0.2** | Classical + ML + one foundation model, full evaluation protocol, model comparison page | The "AI model" ask, judged fairly |
| **v0.3** | Exogenous drivers, probabilistic outputs, alerts, weekly digest, sell/hold simulator | Where real edge and real usefulness are most likely |
| **Later** | Regime models, LLM commentary, API + React front end, multi-spice expansion | Only once v0.2–0.3 prove out |

**Defer:** deep-learning model training from scratch (too little data: about 580 weekly points), real-time anything (prices change once per auction day), and a heavy MLOps stack (a results table and a git-tracked config beat MLflow at this size).

## 4. Architecture

```
  indianspices.com (public price pages / export)
            |
            v
  [1 Ingestion]  fetch newest pages -> parse -> append-only raw store
            |
            v
  [2 Data layer]  raw -> clean (dedupe, fix, flag) -> daily -> weekly index
            |          validation + data-quality report
            v
  [3 Features]  momentum, volatility, mean-reversion, supply, calendar, exogenous
            |
            v
  [4 Modeling]  baselines | statistical | ML | foundation model   (one interface)
            |
            v
  [5 Evaluation]  walk-forward backtest, metrics, significance vs naive,
            |       residual-based intervals, model promotion gate
            v
  [6 Artifacts]  forecast table, backtest results, metrics, run metadata (Parquet/CSV)
            |
            v
  [7 Dashboard]  Streamlit + Plotly reads artifacts only (no heavy compute in UI)

  [8 Orchestration]  scheduled jobs: daily ingest, weekly forecast, alerts/digest
  [9 Quality & ops]  tests, data contracts, drift monitor, logging
```

### Component decisions

| Layer | Recommended choice | Alternatives |
| --- | --- | --- |
| Language / tooling | Python 3.12, `uv`, `ruff`, `pytest` | poetry, pip-tools |
| Storage | Parquet files + DuckDB for queries | SQLite, Postgres (only if multi-user) |
| Dataframes | pandas (polars if speed matters) | polars |
| Validation | Pandera schemas on every layer | Great Expectations (heavier) |
| Statistical models | `statsforecast` (ETS, ARIMA, Theta) | `statsmodels` |
| ML | scikit-learn, LightGBM | XGBoost |
| Foundation model | Chronos-Bolt (`chronos-forecasting`, PyTorch, CPU is fine at this size) | TimesFM, Moirai |
| Intervals | Empirical residuals from backtest, or conformal prediction (`MAPIE`) | Quantile regression |
| Dashboard | Streamlit + Plotly | Dash, Evidence, FastAPI + React (later) |
| Scheduling | GitHub Actions cron (free, simple) | cron on a VM, Prefect |
| Hosting | Streamlit Community Cloud or a small VM / container | Fly.io, Render |
| Experiment tracking | A `results/` table + config in git | MLflow (only if runs multiply) |

### Key design decisions (and why)

1. **Weekly, volume-weighted price index** as the modelling unit. Auction days are irregular and several auctioneers sell each day; a weekly grid is regular and less noisy. Weight = quantity sold, capped at quantity arrived (guards a source typo of 511,177 kg sold vs 52,095 kg arrived).
2. **Model log changes**, not prices: keeps prices positive and makes every model comparable as "cumulative log change from last observation".
3. **Direct multi-horizon** (one model per horizon) rather than recursive one-step forecasting, so errors do not compound.
4. **One model interface** (`predict_path(history, horizon)`) so a new model is a small plug-in and is scored by the same harness automatically.
5. **Walk-forward evaluation only.** Never shuffled cross-validation; features at week *t* may only use data up to *t* (unit-tested for leakage).
6. **Intervals from the model's own backtest errors**, so a model that was often wrong gets a wide band.
7. **Dashboard reads precomputed artifacts.** Fast, reproducible, and what you see is exactly what was evaluated.
8. **Promotion gate:** a model may drive the headline chart for a horizon only if it beats naive there under the rules in Section 6.

### Data contracts (known quirks the pipeline must handle)

- Exact duplicate rows exist in the source (6 rows); drop them.
- `MinPrice = 0` means "not recorded" (288 rows, mostly 2015); treat as missing. 36 more are blank.
- Some numbers arrive as text with thousands separators or stray characters; parse defensively and log repairs.
- A few rows have sold > arrived; cap the weight and flag.
- **Coverage gaps:** Nov 2014 – Sep 2015 is sparse, so the modelling series starts Oct 2015. COVID-era gaps (about 9 weeks in 2020, 6 in 2021) are interpolated and flagged `imputed`; models never use an imputed week as a prediction target.
- The final week is dropped if the data stops before the week ends (partial weeks distort the latest point).
- 21 auctioneers with long names; keep a mapping table to short labels and handle entries/exits (several began in 2024–25).

### Proposed repository layout

```
cardamom-intel/
  AGENTS.md                 # standing instructions for Codex (see Section 7)
  pyproject.toml  uv.lock
  src/cardamom/
    ingest/      fetch.py parse.py            # network + HTML/export parsing
    data/        schema.py clean.py weekly.py # pandera schemas, cleaning, weekly index
    features/    build.py                     # leak-free features
    models/      base.py baselines.py stats.py ml.py foundation.py registry.py
    eval/        backtest.py metrics.py significance.py intervals.py
    serve/       forecast_job.py alerts.py digest.py
  app/           dashboard.py pages/
  jobs/          daily_ingest.py weekly_forecast.py
  tests/         test_clean.py test_features_leakage.py test_backtest.py ...
  data/          raw/ (immutable)  processed/
  results/       backtests/  forecasts/  metrics/
  .github/workflows/  ingest.yml  forecast.yml  ci.yml
```

## 5. Phased plan

Effort is a rough guide for one developer working with an AI coding assistant, in focused sessions.

| # | Milestone | Deliverables | Done when | Effort |
| --- | --- | --- | --- | --- |
| M0 | Repo & guardrails | Repo, `pyproject`, CI (ruff + pytest), `AGENTS.md`, sample data committed | CI green on an empty-ish repo; one test passes | 0.5 day |
| M1 | Data layer | Loader, cleaning, daily and weekly series, Pandera schemas, data-quality report | Reproduces 5,940 → 5,934 rows; weekly series 2015-10 → latest complete week; cleaning rules each have a test | 1–2 days |
| M2 | Ingestion | Incremental fetcher (find the real data endpoint or parse paginated HTML), append-only raw store, idempotent re-runs | Running twice adds 0 duplicate rows; a new auction day appears after one run | 1–2 days |
| M3 | Descriptive dashboard | Overview, seasonality, volatility, supply-vs-price, auctioneer, data-quality pages | Every chart renders from stored data; numbers match a spot-check in a notebook | 2–3 days |
| M4 | Evaluation harness + baselines | Model interface, walk-forward backtest, metrics, naive/drift/seasonal-naive, leakage test | Harness reproduces baseline numbers; leakage test fails if a future value is injected | 1–2 days |
| M5 | Model bake-off | ETS/ARIMA/Theta, Ridge, LightGBM, Chronos-Bolt, ensemble; skill table by horizon | Comparison page shows all models vs naive with significance flags | 2–4 days |
| M6 | Probabilistic output + forecast page | Prediction bands, P(up), calibration check, "model status" badge per horizon (beats naive / no skill) | Forecast chart renders with bands; coverage on a held-out period is within a few points of nominal | 1–2 days |
| M7 | Exogenous drivers | Rainfall, FX, calendar, export data as optional feature sets; ablation report | Each driver has a keep/drop decision backed by walk-forward results | 2–5 days |
| M8 | Automation & alerts | Scheduled ingest + forecast, alerts, weekly digest, deploy | Unattended for 2 weeks with no manual fix; failures notify you | 1–3 days |
| M9 | Stretch | Sell/hold simulator, regime model, LLM commentary, API | Chosen by what M8 users actually ask for | open |

**Suggested order of value:** M0 → M1 → M3 gives a useful dashboard early (even before any model). M4 → M5 → M6 then answers the forecasting question rigorously. M2 can run in parallel with M3.

## 6. Evaluation protocol and the promotion gate

**Backtest design:** expanding window, re-fit every 2–4 weeks, horizons 1–12 weeks, evaluate on at least the last 3 years and also on a longer window since 2020 (covering the 2020–22 downturn). Report both.

**Metrics (per model and horizon):**

- MAE on log change and MAPE on price; MASE relative to naive.
- Skill vs naive = 1 − MAE\_model / MAE\_naive (positive means better).
- Pinball loss / interval score for the quantile outputs; empirical coverage of the 80% band.
- Directional accuracy against the base rate of up-moves, with a binomial test (hits above 50% are meaningless if moves are mostly up in the sample).
- Diebold–Mariano test vs naive, with a small-sample correction, since backtest windows overlap.

**Promotion gate:** a model drives the headline forecast at horizon *h* only if it has positive skill vs naive, a significant DM result (or at least consistent positive skill across both backtest windows), and calibrated bands. Everything else is displayed as "baseline + risk band, no demonstrated edge".

**Guardrails against fooling ourselves:** pick hyperparameters on an earlier window, report on a later untouched window; log every model tried (to count how many comparisons were made); never tune on the final test period.

## 7. Working effectively with Codex

**Put standing rules in `AGENTS.md` at the repo root** (Codex reads it automatically). Suggested content:

```
# AGENTS.md
## Project
Cardamom auction price analytics: weekly price index, walk-forward model evaluation, Streamlit dashboard.
## Commands
- Install: uv sync
- Test: uv run pytest -q
- Lint: uv run ruff check . && uv run ruff format --check .
- Pipeline: uv run python -m cardamom.pipeline
- Dashboard: uv run streamlit run app/dashboard.py
## Non-negotiable rules
- Evaluation is walk-forward only. Features at time t use data <= t. Every new feature gets a leakage test.
- Never edit data/raw/. Cleaning lives in src/cardamom/data/clean.py and every rule has a test.
- All models implement predict_path(history, horizon) and are scored by eval/backtest.py. Do not write one-off evaluation code.
- The dashboard reads artifacts from results/ and processed data only; no model fitting in the UI.
- Do not change evaluation windows, metrics or the promotion gate without asking.
- Small PRs: one milestone task at a time, tests included, CI green before finishing.
## Data facts
- Weekly weeks end Sunday; series starts 2015-10-05; imputed weeks are flagged and never used as targets.
- price weight = min(qty_sold, qty_arrived); MinPrice 0 means missing.
```

**Task slicing:** give Codex one milestone task at a time, each with acceptance tests. Example first prompts:

- **M1:** "Implement `src/cardamom/data/clean.py` and `weekly.py` per the data contract in PLAN.md. Write tests for each rule (dedupe, min-price-zero → NaN, weight cap, imputed flag, partial last week). Do not touch data/raw."
- **M4:** "Implement the `Forecaster` interface and `eval/backtest.py` (expanding window, step and horizon configurable). Add a test that injects a future value and proves the features and forecasts do not change."
- **M5:** "Add one model per PR (statsforecast ETS, then LightGBM, then Chronos-Bolt) behind the registry. Report skill vs naive by horizon in `results/metrics/`. Do not tune on the last 3 years."

**Tips:** keep this plan in the repo as `docs/PLAN.md` and tell Codex to read it; ask it to run tests and show output before declaring a task done; review model code for leakage by hand, because that is the failure mode tests catch least reliably.

## 8. Risks and open questions

**Risks**

- **Forecast skill may be low or absent** (evidence so far). Mitigation: the promotion gate and the descriptive/decision-support products carry the value.
- **Source site changes or blocks scraping.** Mitigation: polite rate limits, caching, a parser test with saved HTML, and a fallback to the manual export you already captured. Check the site's terms and robots rules before automating.
- **Structural breaks** (floods, lockdowns, export shocks) invalidate history. Mitigation: regime flags, both backtest windows, wide bands after high-volatility periods.
- **Small data** (about 580 weekly points): favours simple models, regularisation and ensembles over large networks.
- **Overfitting to the backtest** through many model trials. Mitigation: untouched final window, count of trials.

**Questions to settle (they change priorities)**

1. Who is the user: a grower deciding when to sell, a trader/exporter, or an analyst? This determines whether M9 starts with the sell/hold simulator or alerts.
2. Decision horizon that matters most: next week, next month, or the season?
3. Where will it run: your laptop, a small cloud VM, or a public page?
4. Is the goal a portfolio/learning project (breadth of techniques) or an operational tool (reliability first)? That decides how far to go on M7–M9.
5. Do you have access to private data (own sales, grades, moisture/quality)? Even a little would add more signal than public price history.

## 9. What already exists

A working prototype covers parts of M1, M4 and M5 (cleaning, weekly index, leak-free features, walk-forward backtest with naive, drift, Ridge, GBM and an ensemble, plus empirical prediction intervals). It is a good reference implementation for Codex to extend or replace; it was not run against a dashboard because the Streamlit/Plotly layer could not be tested in my environment.
