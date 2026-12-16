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
and average weekly pace of the last 13-week move). The latest forecast
artifact uses the recent window for its residual bands.

MASE is the ratio of model to naive log-change MAE on matched forecasts.
The two-sided directional binomial test uses the majority direction among
weeks with a directional call. The two-sided Diebold–Mariano test uses
paired absolute log errors, Bartlett weights through lag `h−1` on the
origin-ordered pairs, and the Harvey–Leybourne–Newbold correction.
Pinball losses and coverage use residual quantiles formed from targets
already observed at each origin. The report shows how many rows had a
calibrated interval.

The `model-bakeoff` extra enables the `ets`, `arima`, and `theta` models.
The registry uses ETS(A,N,N), ARIMA(1,1,0) with CSS-ML, and standard Theta,
all fitted on log prices. A 2019 walk-forward comparison selected period 1
over the 52-week candidate for each family using mean log MAE across horizons.
Both report windows start after that comparison.

```bash
uv run --locked --extra model-bakeoff python -m cardamom.pipeline --models naive ets arima theta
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
- The optional `chronos` adapter in `src/cardamom/models/foundation.py` is untested. Its dependencies are available through `uv sync --extra chronos`.

## Incremental ingestion

`uv run python -m cardamom.ingest.fetch --max-pages 3 --dry-run` requests the
newest archive pages with plain HTTPS GETs and prints the rows it finds. The
first request uses the bare archive URL and later pages use `?page=N`. Drop `--dry-run` to append
a Parquet batch to `data/raw/store/` on macOS or Linux. The command stops
after scanning the full date of the first known auction. A page limit or
layout error aborts the batch if the scan cannot establish that overlap.
The default pipeline reads the immutable export together with these batches.
An alternate `--raw` input is processed independently.
