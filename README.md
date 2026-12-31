# Cardamom price forecast

This project builds a Sunday-ending, volume-weighted small-cardamom auction price index in ₹/kg
from Indian Spices Board records. It evaluates 1–12 week forecasts with a walk-forward backtest.
The Streamlit dashboard covers market overview, forecast, seasonality, volatility, supply and
price, auctioneers, and data quality.

## Current forecast

The checked-in [Forecast page bundle](artifacts/forecast_page.json) uses the
[11-model M6 split-calibration run](results/metrics/aa65facb701b4403b149887aa70d721b.csv)
through **13 December 2026**. None of the 120 challenger–horizon pairs passes the gate.
The headline at every horizon carries forward **₹2,668.41/kg** with a historical risk band
and the label **“no demonstrated edge”**. At four weeks the target is 10 January 2027 and
the range is ₹2,392.08–3,050.59/kg. This is a saved forecast snapshot.
[D1 production reconciliation](docs/PREDICTION_REVIEW.md#production-artifact)

The [earlier model report](docs/MODEL_REPORT.md) found ETS passes at 7, 8, 10 and 12 weeks
using its rolling coverage estimates. Under M6, the point scores match, and bands are
calibrated on residuals whose targets precede the test window. Recent held-out coverage at
those four horizons was 94.74%, 92.11%, 94.59% and 94.59%, respectively. Each exceeds the
85% ceiling for the nominal 80% band. M6 also puts the largest ETS point gain across the
two windows below 0.001% of naive log MAE.
[Earlier ten-model run](results/metrics/fbc897b11f3743a5b59cb71bda4cb89e.csv) ·
[D1 comparison](docs/PREDICTION_REVIEW.md#research-decisions-against-m6)

## Run locally offline

From the repository root, use Python 3.12, uv and the locked development environment.
Offline setup requires the dependencies to be installed or cached locally. The dashboard
extra supplies Streamlit and Plotly. The model-bakeoff extra supplies StatsForecast and
LightGBM. On macOS, LightGBM also needs a locally provisioned OpenMP runtime
(`libomp`). [Dependencies](pyproject.toml) · [CI configuration](.github/workflows/ci.yml)

```sh
uv sync --locked --offline --extra dashboard --extra model-bakeoff
uv run --locked --offline --extra dashboard --extra model-bakeoff pytest -q
uv run --locked --offline ruff check .
uv run --locked --offline ruff format --check .
```

Open the checked-in snapshot directly. The app displays precomputed results.

```sh
uv run --locked --offline --extra dashboard streamlit run app/dashboard.py
```

To run the default pipeline offline, set its three output directories to temporary
storage in Python before invoking the normal CLI.
The default input is the immutable export plus any existing Parquet batches in
`data/raw/store/`. Pass `--raw` with a different input path to process that input independently.
[Pipeline CLI](src/cardamom/pipeline.py) · [Input paths](src/cardamom/config.py)

```sh
workdir=$(mktemp -d)
pipeline_local() {
  uv run --locked --offline --extra dashboard --extra model-bakeoff python -c '
import sys
from pathlib import Path
from cardamom import config, pipeline

output = Path(sys.argv.pop(1))
config.PROCESSED_DIR = output / "processed"
config.ARTIFACT_DIR = output / "artifacts"
config.RESULTS_DIR = output / "results"
pipeline.main()
' "$workdir" "$@"
}
pipeline_local
```

The default run writes a local snapshot in the temporary `artifacts/` and `processed/`
directories. A bare `python -m cardamom.pipeline` uses the repository paths. In this
checkout that command is blocked before scoring because its seven-model roster differs
from the existing 11-model bundle. The [failed refresh manifest](results/runs/141e0198a8c541f7990d633705462034/manifest.json)
records the same guard.

### Model rosters

| Command or saved run | Model roster and behavior |
| --- | --- |
| `pipeline_local` | `naive`, `drift`, `ridge`, `gbm`, `ensemble`, `seasonal_naive`, `momentum`. Both windows, four-week origin step. |
| `pipeline_local --fast` | The same seven models with an eight-week step. Archives a smoke run. Use the four-week grid for official comparisons. |
| `pipeline_local --legacy` | `naive`, `drift`, `ridge`, `gbm`, `ensemble`. Recent window only, original CSV formats and interval behavior. Archives output and only exports into a fresh artifact location or its own prior publication. [Seed baseline](docs/baseline/) |
| `pipeline_local --models naive ets arima theta` | The four listed models, with StatsForecast from the model-bakeoff extra. The 2019 selection of the nonseasonal settings is historical. [Trial log](results/trials.csv) |
| `pipeline_local --models naive lgbm lgbm_quantile` | The three listed models, with LightGBM from the model-bakeoff extra. The generic pipeline uses split bands. The [historical LightGBM report](docs/LIGHTGBM_REPORT.md) also archives a separate native-quantile diagnostic. |
| [Offline refresh rehearsal](docs/OFFLINE_REFRESH.md) | Requires an explicit roster including naive. The documented fixture run uses `naive` and `momentum`. The digest, ledger and dashboard read saved forecasts. |
| [Saved M6 bundle](artifacts/forecast_page.json) | The seven default models plus `ets`, `arima`, `theta` and `chronos`. The default roster is fixed regardless of installed extras. |

Outside legacy mode, `--models` replaces the defaults and inserts `naive` if omitted.
Explicit rosters archive candidate runs by default. An explicit `--run-kind scheduled_refresh`
uses the official origin step and checks the roster of any existing forecast publication.
The run kind is a local pipeline option. Scheduling is pending.

The Chronos adapter needs the `chronos` extra and a local
`models_cache/chronos-bolt-small` checkpoint. The generic pipeline uses split bands
when `chronos` is explicitly selected. The historical `scripts/eval_chronos.py` instead
evaluates naive and Chronos using the saved processed weekly CSV, uses Chronos native
quantiles and earlier rolling naive bands, and writes to the repository trial log.
Its historical log records only the Chronos trial.
[Chronos adapter](src/cardamom/models/foundation.py) ·
[Historical Chronos metrics](results/metrics/56b3076a4ab947e1b6cdc66ff939d490.csv)

## Evaluation and artifacts

[PLAN §6](docs/PLAN.md#6-evaluation-protocol-and-the-promotion-gate) defines the evaluation
protocol. The official expanding backtest uses a 150-week minimum history and a four-week
origin step. It covers `recent_3y` (156 weeks) and `since_2020` (from 1 January 2020).
Imputed origins and targets are excluded. Skill is `1 − MASE`, with MASE defined here as
the ratio of model to naive log-change MAE on matched forecasts. The gate requires positive
skill and 75–85% inclusive empirical coverage of the nominal 80% band in both windows.
Positive skill in both windows satisfies the DM alternative. A favorable two-sided DM
result (positive skill and p < 0.05 in the same window) is reported separately.
[Backtest](src/cardamom/eval/backtest.py) · [Gate](src/cardamom/eval/gate.py)

The corrected DM test uses lag `h−1` on the ordered scored origins. One origin lag
normally spans four calendar weeks. The directional binomial test compares accuracy
with the majority direction among cases with a call. The reporting windows and long
horizons overlap. [Metrics](src/cardamom/eval/metrics.py) ·
[D1 evidence limitations](docs/PREDICTION_REVIEW.md#how-much-weight-the-results-carry)

Each test window uses q10, q50 and q90 of its own frozen pre-window residuals, using the
preceding 156 weeks subject to the minimum training history. The latest forecast uses the
recent calibration split. The Forecast page chooses a headline independently at each
horizon and displays observed coverage and available sample counts. Passing models are
ranked by recent skill, then longer-window skill, then model name. P(up) is the share
of historical residual scenarios above the last price, with an approximate 95% Wilson
range. [Split calibration](src/cardamom/eval/intervals.py) ·
[Forecast selection](src/cardamom/analytics/forecast.py)

| Location | Format and role |
| --- | --- |
| `data/processed/` | `auctions_clean.csv`, `daily.csv` and `weekly.csv`. |
| `artifacts/` | `data_quality.csv`, `backtest.csv`, `metrics.csv`, `forecast.csv`, `meta.json` and, for two-window runs, the dashboard's `forecast_page.json`. The forecast CSV calls the model point `price_med`. Version 2 JSON uses `price_point` and supplies a separate residual-adjusted `price_q50`. |
| `results/` | `trials.csv` and `metrics/<run_id>.csv` record scored runs. Versioned `runs/<run_id>/manifest.json` files record input hashes, settings, roster and run status. Completed pipeline runs keep hashed files under `snapshot/`, including `calibration.csv` for two-window runs. |
| Fixture state | Private incremental Parquet, a SQLite issue and settlement ledger, archived runs and attempt JSON. Set `CARDAMOM_SNAPSHOT_DIR` to its `artifacts/` directory to read the edition selected by `current.json`. |

Versioned dashboard snapshots check run IDs, cutoffs, roster and published hashes.
The checked-in M6 JSON predates that format and uses `price_med` as the model point.
A separate q50 and some sample counts are unavailable. The checked-in five-model
`meta.json` and standalone CSVs are older than this 11-model JSON. The legacy reader
accepts the matching weekly cutoff and uses the JSON for headline selection. The mixed
files lack a shared run identity.
[Dashboard reader](src/cardamom/dashboard_data.py) ·
[D1 artifact inventory](docs/PREDICTION_REVIEW.md#production-artifact)

Use the same inputs and arguments for a deterministic replay. The candidate and replay
below each evaluate `naive` and `momentum` in the temporary workspace created above.
The replay verifies CSV hashes and adds zero trial rows. Retrying a completed ID reads
its archived result. Changed inputs, code or settings require a new run ID.

```sh
pipeline_local --models naive momentum --run-id study-1
pipeline_local --models naive momentum --run-id study-1-replay --replay-of study-1
```

## Research and operations status

- **Research round closed.** D1 recorded zero passes across 156 distinct challenger–horizon
  pairs in M6, E1 and L1. The volatility-scaled band stopped after one comparison. The
  arrivals feature is retained for research only. LightGBM is archived, and a same-run paired
  comparison against scikit-learn GBM is deferred. Both reporting windows have already
  been inspected. The saved evidence contains zero eligible prospective pairs.
  [D1 decision and run inventory](docs/PREDICTION_REVIEW.md) ·
  [Calibration comparison](results/calibration_comparison.csv) · [Arrivals ablation](results/ablation.csv)
- **External sources deferred.** Idukki/Kerala rainfall, USD/INR, festival calendars and
  exports/imports lack verified local point-in-time releases. Zero external models were
  scored. [Deferral and missing evidence](results/runs/e3-external-deferred-2026-12-30/deferral.md)
- **Operations rehearsed offline.** Use the [fixture refresh, ledger and digest guide](docs/OFFLINE_REFRESH.md).
  The archive fetch command in [AGENTS.md](AGENTS.md) makes live HTTPS requests even with
  `--dry-run`. That flag suppresses the Parquet append. Only incremental batches belong in the
  gitignored store. Live source access requires separate authorization.
- **Deployment and delivery pending.** The Actions schedule is a disabled draft.
  Versioned releases, private object storage, the operational roster, host, recipients and
  monitoring are proposals or pending decisions. M8 still requires verified live recovery,
  deployment and delivery evidence and 14 unattended days including two weekly cycles.
  M9 is deferred pending a specific user need. [Runbook](docs/OPERATIONS_RUNBOOK.md) ·
  [Operations log](docs/OPERATIONS_LOG.md)

[AGENTS.md](AGENTS.md) records repository rules and earlier command shorthand.
Use the offline commands above for current local work. The [original plan](docs/PLAN.md),
[original prompts](docs/CODEX_PROMPTS.md), [18 December updated plan](docs/PLAN_UPDATED_GOAL.MD)
and [updated prompts](docs/CODEX_PROMPTS_UPDATED.MD) record decisions and proposals at the
time they were written. The original prototype predated the current dashboard and test suite.
The updated plan's LightGBM gap and endpoint-only forecast selection predate the archived
LightGBM comparison and the per-horizon selector described above. The
[30 December D1 review](docs/PREDICTION_REVIEW.md) records the outcomes for this round.
