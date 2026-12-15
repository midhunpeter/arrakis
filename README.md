# Cardamom price forecast: prototype

Walk-forward forecasting prototype on Indian Spices Board small-cardamom auction data
(5,940 auction rows, 2014-11-07 .. 2026-12-14). It covers data cleaning, a weekly price index,
leak-free features, four baseline/ML forecasters, a rolling backtest and empirical prediction intervals.
**There is no dashboard yet** (milestone M3 in `docs/PLAN.md`).

## Quick start

From the repository root with uv installed, use the locked Python 3.12 environment.

```bash
uv sync --locked
uv run pytest -q
uv run python -m cardamom.pipeline   # ~45 s -> data/processed/, artifacts/
```

## What is in here
| Path | Purpose |
|---|---|
| `data/raw/spicesboard_export.datauri.txt` | The site's "export to Excel" payload exactly as captured (canonical input) |
| `data/reference/*.xlsx` | Same data already converted/cleaned, for eyeballing only |
| `src/cardamom/ingest/` | Parses the payload and records 8 malformed-number repairs |
| `src/cardamom/data/` | Auction cleaning, daily and weekly series |
| `src/cardamom/features/` | Momentum, volatility, mean-reversion, supply, seasonality features |
| `src/cardamom/models/` | `naive`, `drift`, `ridge`, `gbm`, `ensemble`, optional `chronos` |
| `src/cardamom/eval/` | Rolling-origin backtest, metrics, residual intervals, forecast table |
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
- Nothing network-facing exists yet: ingestion works from a saved export file only.
