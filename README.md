# Cardamom price forecast: prototype

Walk-forward forecasting prototype on Indian Spices Board small-cardamom auction data
(5,940 auction rows, 2014-11-07 .. 2026-12-14). It covers data cleaning, a weekly price index,
leak-free features, four baseline/ML forecasters, a rolling backtest and empirical prediction intervals.
The Streamlit dashboard includes Market overview, Seasonality, Volatility, Supply vs price,
Auctioneers, and Data quality.

## Quick start

From the repository root with uv installed, use the locked Python 3.12 environment.

```bash
uv sync --locked --extra dashboard
uv run --locked --extra dashboard pytest -q
uv run python -m cardamom.pipeline   # ~45 s -> data/processed/, artifacts/
```

## Run the dashboard

Generate the daily and weekly CSVs and run metadata with the pipeline, then launch
the overview from the repository root.

```bash
uv run --locked python -m cardamom.pipeline
uv run --locked --extra dashboard streamlit run app/dashboard.py
```

The sidebar shows the data cutoff and generation time. Use the date slider and
the linear or log scale control to explore the weekly chart. The KPI tiles
summarize the latest published week, and the chart controls change only the view.

## Forecast evaluation

The default pipeline evaluates `recent_3y` on the original 156-week window and
`since_2020` from the first eligible origin on or after 2020-01-01. Use
`uv run --locked python -m cardamom.pipeline --legacy` to reproduce the
original recent-window metrics and forecast artifacts.

Each evaluation writes a run CSV under `results/metrics/` and appends one
trial per model and evaluation configuration to `results/trials.csv`. The
default run includes seasonal naive (a 52-week lag) and momentum (the sign
and average weekly pace of the last 13-week move).

MASE is the ratio of model to naive log-change MAE on matched forecasts.
The two-sided directional binomial test uses the majority direction among
weeks with a directional call. The two-sided Diebold–Mariano test uses
paired absolute log errors, Bartlett weights through lag `h−1` on the
origin-ordered pairs, and the Harvey–Leybourne–Newbold correction.
Pinball losses and coverage use the 10th, 50th, and 90th percentiles of
historical forecast errors. Each test window uses a fixed set of residuals
from the preceding 156 weeks, subject to the minimum training history.
Every calibration target predates the first test origin. The metrics
report includes the calibration sample size, cutoff, and held-out coverage.

The Forecast page reads `artifacts/forecast_page.json` and verifies its run
ID, weekly cutoff and published file hashes for versioned snapshots. It
selects a passing model independently for each plotted horizon, with naive
and a historical risk range when the gate has no passing model. The page
labels model changes, reports nominal and observed coverage with both
windows' sample counts, and flags coverage outside 75–85%.

The model point and residual-adjusted q50 are displayed separately. The
latest forecast uses the recent window's calibration split. The P(price up)
range is an approximate 95% Wilson interval based on the share of historical
scenarios above the latest price. Historical bundles can be displayed with
unavailable fields marked accordingly.

The `model-bakeoff` extra enables the `ets`, `arima`, and `theta` models.
The registry uses ETS(A,N,N), ARIMA(1,1,0) with CSS-ML, and standard Theta,
all fitted on log prices. A 2019 walk-forward comparison selected period 1
over the 52-week candidate for each family using mean log MAE across horizons.
Both report windows start after that comparison.

```bash
uv run --locked --extra model-bakeoff python -m cardamom.pipeline --models naive ets arima theta
```

The `lgbm` and `lgbm_quantile` forecasters use the same `model-bakeoff` extra.
On macOS, the LightGBM wheel also needs the OpenMP runtime from `brew install libomp`.
The [LightGBM report](docs/LIGHTGBM_REPORT.md) links the frozen configuration,
trial log and the paired results. To reproduce the search and evaluation
without publishing dashboard artifacts, use separate research output storage.

```bash
research_dir=$(mktemp -d)
uv run --locked --extra model-bakeoff python -m cardamom.eval.lightgbm_bakeoff tune --results-dir "$research_dir"
uv run --locked --extra model-bakeoff python -m cardamom.eval.lightgbm_bakeoff evaluate --results-dir "$research_dir"
```

## What is in here
| Path | Purpose |
|---|---|
| `data/raw/spicesboard_export.datauri.txt` | The site's "export to Excel" payload exactly as captured (canonical input) |
| `data/reference/*.xlsx` | Same data already converted/cleaned, for eyeballing only |
| `src/cardamom/ingest/` | Parses the payload and records 8 malformed-number repairs |
| `src/cardamom/data/` | Auction cleaning, daily and weekly series |
| `data/reference/auctioneers.csv` | Source names and short labels for known auctioneers |
| `artifacts/data_quality.csv` | Pipeline report with source issue counts, repair details, imputed ranges, and auctioneer coverage |
| `src/cardamom/features/` | Momentum, volatility, mean-reversion, supply, seasonality features |
| `src/cardamom/models/` | `naive`, `drift`, `ridge`, `gbm`, `ensemble`, optional `chronos` |
| `src/cardamom/eval/` | Rolling-origin backtest, metrics, residual intervals, forecast table |
| `src/cardamom/analytics/` | Market overview calculations and Plotly figure construction |
| `app/dashboard.py` | Streamlit entry point and page navigation |
| `src/cardamom/pipeline.py` | End-to-end run, writes artifacts |
| `docs/baseline/` | Reference outputs to reproduce after refactors |

## What the prototype found (read before building on it)
Over the last 3 years (39 origins, 1-12 weeks ahead), **no model beat the naive "price stays the same"
baseline**. Skill vs naive (positive = better) at 4 / 12 weeks: ridge -0.11 / -0.08, gbm -0.29 / -0.29,
ensemble -0.14 / -0.17. Directional accuracy was roughly a coin flip. A longer test since 2020 with a lightly
regularised ridge was close to naive. Samples are small and overlapping, so this means "no evidence of skill
yet", not "impossible". The forecast table the pipeline writes is therefore **not a trading signal**.

## Test environment
- CI runs Ruff lint and format checks and pytest on Python 3.12 using `uv.lock`.
- The `chronos` extra enables offline evaluation with `uv run --offline --extra chronos python scripts/eval_chronos.py` once the dependencies and the `models_cache/chronos-bolt-small` checkpoint are in place.

## Incremental ingestion

`uv run python -m cardamom.ingest.fetch --max-pages 3 --dry-run` requests the
newest archive pages with plain HTTPS GETs and prints the rows it finds. The
first request uses the bare archive URL and later pages use `?page=N`. Drop `--dry-run` to append
a Parquet batch to `data/raw/store/` on macOS or Linux. The command stops
after scanning the full date of the first known auction. A page limit or
layout error aborts the batch if the scan cannot establish that overlap.
The default pipeline reads the immutable export together with these batches.
An alternate `--raw` input is processed independently.

## Run manifests and replay

The pipeline writes its plan to `results/runs/<run_id>/manifest.json` before
scoring. A completed run keeps a snapshot of the weekly index, forecasts,
backtest rows, metrics and calibration residuals in that directory. The
manifest records file hashes and the model roster. The dashboard verifies the
published run ID and file hashes. Older, unversioned artifacts remain readable.

The default full run refreshes the dashboard. Explicit `--models` and
`--fast` runs archive research outputs by default. Use
`--run-kind scheduled_refresh` with an explicit roster to publish that roster
into a fresh output directory. An existing forecast publication requires the
same roster on refresh, including historical forecast bundles. Legacy output is archived with its original CSV
format and is also exported to the usual paths when starting with an empty
artifact directory.

```bash
uv run --locked --offline python -m cardamom.pipeline --models naive momentum --run-id study-1
uv run --locked --offline python -m cardamom.pipeline --models naive momentum --run-id study-1-replay --replay-of study-1
```

Use the same model, input and evaluation arguments for a replay. It checks
the frozen plan and exact CSV hashes and records the replay without adding
trial rows. Retrying the same ID resumes a failed attempt or reads the
completed snapshot. Changed inputs or settings require a new run ID.
