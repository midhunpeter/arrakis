# AGENTS.md

## Project
Cardamom auction price analytics: clean the Indian Spices Board small-cardamom auction history, build a
weekly price index, evaluate forecasters with a walk-forward backtest, and (to be built) serve a Streamlit
dashboard. Full plan: `docs/PLAN.md`. Ready-made task prompts: `docs/CODEX_PROMPTS.md`.

## Commands (current state; M0 will migrate to uv)
- Setup: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt -r requirements-dev.txt`
- Tests: `python -m pytest -q`            (run from the repo root)
- Pipeline: `python -m cardamom.pipeline`  (~45 s; `--fast` halves it) -> writes `data/processed/` and `artifacts/`
- Lint: `ruff check . && ruff format --check .`

## Non-negotiable rules
1. Evaluation is walk-forward only. A feature at week t may use data <= t. Every new feature or model needs
   a leakage test (see `tests/test_features_models.py` for the pattern).
2. `data/raw/` is immutable. Never edit it. All cleaning lives in `cardamom/data.py` and `cardamom/ingest.py`,
   and every rule has a test.
3. Every forecaster implements `predict_path(weekly, horizon) -> np.ndarray` (cumulative log change from the
   last observed week, h = 1..horizon) and is scored by `cardamom/backtest.py`. No one-off evaluation code.
4. The dashboard reads files from `artifacts/` and `data/processed/` only. No model fitting in the UI.
5. Do not change evaluation windows, metrics definitions or the promotion gate without asking first.
6. A model may be shown as a headline forecast for a horizon only if it beats the naive baseline there
   (see Evaluation in `docs/PLAN.md`). Otherwise show naive + risk band and label it "no demonstrated edge".
7. Small, reviewable changes: one task at a time, tests included, tests green before you stop.
8. Before declaring done: run the tests and the pipeline, and paste the output summary in your reply.

## Data facts
- Weekly index: weeks end Sunday, volume-weighted average price (Rs/kg). Weight = min(qty_sold, qty_arrived).
- Series starts 2015-10-05 (earlier data has multi-month gaps). Gap weeks (COVID 2020/2021) are interpolated in
  log space and flagged `imputed`; imputed weeks are never used as prediction targets.
- `price_min == 0` in the source means "not recorded". Exact duplicate rows exist in the source and are dropped.
- The final week is dropped if auction data stops before that week ends.
- Baseline numbers to reproduce after any refactor: `docs/baseline/{weekly,metrics,forecast}.csv`.
