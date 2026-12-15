# Cardamom price forecast: prototype

Walk-forward forecasting prototype on Indian Spices Board small-cardamom auction data
(5,940 auction rows, 2014-11-07 .. 2026-12-14). It covers data cleaning, a weekly price index,
leak-free features, four baseline/ML forecasters, a rolling backtest and empirical prediction intervals.
**There is no dashboard yet** (milestone M3 in `docs/PLAN.md`).

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python -m cardamom.pipeline          # ~45 s -> data/processed/, artifacts/
```

## What is in here
| Path | Purpose |
|---|---|
| `data/raw/spicesboard_export.datauri.txt` | The site's "export to Excel" payload exactly as captured (canonical input) |
| `data/reference/*.xlsx` | Same data already converted/cleaned, for eyeballing only |
| `cardamom/ingest.py` | Parses the payload; repairs 8 malformed numbers and logs each |
| `cardamom/data.py` | Auction cleaning, daily and weekly series |
| `cardamom/features.py` | Momentum, volatility, mean-reversion, supply, seasonality features |
| `cardamom/models.py` | `naive`, `drift`, `ridge`, `gbm`, `ensemble`, optional `chronos` |
| `cardamom/backtest.py` | Rolling-origin backtest, metrics, residual intervals, forecast table |
| `cardamom/pipeline.py` | End-to-end run, writes artifacts |
| `docs/baseline/` | Reference outputs to reproduce after refactors |

## What the prototype found (read before building on it)
Over the last 3 years (39 origins, 1-12 weeks ahead), **no model beat the naive "price stays the same"
baseline**. Skill vs naive (positive = better) at 4 / 12 weeks: ridge -0.11 / -0.08, gbm -0.29 / -0.29,
ensemble -0.14 / -0.17. Directional accuracy was roughly a coin flip. A longer test since 2020 with a lightly
regularised ridge was close to naive. Samples are small and overlapping, so this means "no evidence of skill
yet", not "impossible". The forecast table the pipeline writes is therefore **not a trading signal**.

## Tested with, and not tested
- Tested: Python 3.12, pandas 3.0.6, numpy 2.5.4, scikit-learn 1.9.1. Other versions are untested.
- Tests are plain functions (no fixtures). They were executed through a minimal runner because `pytest`
  could not be installed where this was written: 11/11 pass that way; confirm once with `python -m pytest`.
- `chronos` adapter in `models.py` has **never been run** (no torch or network available). Treat as a sketch.
- Nothing network-facing exists yet: ingestion works from a saved export file only.
