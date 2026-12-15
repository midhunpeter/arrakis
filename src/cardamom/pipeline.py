"""End-to-end pipeline:  raw export -> clean -> weekly series -> backtest -> forecast -> artifacts.

python -m cardamom.pipeline                # default models
python -m cardamom.pipeline --fast         # fewer backtest origins (~4x quicker)
python -m cardamom.pipeline --models naive ridge gbm chronos
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone

from . import config
from .data import clean_auctions, daily_series, load_raw, weekly_series
from .eval.backtest import rolling_backtest
from .eval.intervals import forecast_table
from .eval.metrics import metrics
from .models import get_models


def run(
    raw_path=config.RAW_FILE, model_names=None, step=config.BACKTEST_STEP, verbose=True
):
    model_names = model_names or config.DEFAULT_MODELS
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    raw = load_raw(raw_path)
    clean = clean_auctions(raw)
    daily, weekly = daily_series(clean), weekly_series(clean)
    clean.to_csv(config.PROCESSED_DIR / "auctions_clean.csv", index=False)
    daily.to_csv(config.PROCESSED_DIR / "daily.csv")
    weekly.to_csv(config.PROCESSED_DIR / "weekly.csv")
    if verbose:
        print(
            f"data   : {len(raw):,} raw rows -> {len(clean):,} clean; weekly series {len(weekly)} weeks "
            f"({weekly.index[0]:%Y-%m-%d} .. {weekly.index[-1]:%Y-%m-%d}), {int(weekly['imputed'].sum())} imputed"
        )

    models = get_models(model_names)
    bar = (
        (lambda k, n: print(f"\rbacktest: origin {k}/{n}", end="", flush=True))
        if verbose
        else None
    )
    bt = rolling_backtest(weekly, models, step=step, progress=bar)
    if verbose:
        print()
    mets = metrics(bt)
    fc = forecast_table(weekly, models, bt)

    bt.to_csv(config.ARTIFACT_DIR / "backtest.csv", index=False)
    mets.to_csv(config.ARTIFACT_DIR / "metrics.csv", index=False)
    fc.to_csv(config.ARTIFACT_DIR / "forecast.csv", index=False)
    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_through": str(weekly.index[-1].date()),
        "last_price": float(weekly["price"].iloc[-1]),
        "models": model_names,
        "horizon_weeks": config.HORIZON,
        "backtest_weeks": config.BACKTEST_WEEKS,
        "backtest_step": step,
        "interval": list(config.INTERVAL),
        "n_backtest_rows": int(len(bt)),
    }
    (config.ARTIFACT_DIR / "meta.json").write_text(json.dumps(meta, indent=2))
    if verbose:
        print(f"done in {time.time() - t0:.0f}s -> {config.ARTIFACT_DIR}")
    return weekly, bt, mets, fc


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--raw", default=str(config.RAW_FILE))
    ap.add_argument("--models", nargs="+", default=config.DEFAULT_MODELS)
    ap.add_argument(
        "--fast", action="store_true", help="backtest every 8 weeks instead of 4"
    )
    a = ap.parse_args()
    run(a.raw, a.models, step=8 if a.fast else config.BACKTEST_STEP)


if __name__ == "__main__":
    main()
