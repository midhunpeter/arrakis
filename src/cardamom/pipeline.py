"""End-to-end pipeline:  raw export -> clean -> weekly series -> backtest -> forecast -> artifacts.

python -m cardamom.pipeline                # default models, both evaluation windows
python -m cardamom.pipeline --legacy       # original run and output columns
python -m cardamom.pipeline --fast         # fewer backtest origins (~4x quicker)
python -m cardamom.pipeline --models naive ridge gbm chronos
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone

import pandas as pd

from . import config
from .data import clean_auctions, daily_series, weekly_series
from .data.clean import load_raw_with_repairs
from .data.quality import build_quality_report, write_quality_report
from .data.schema import CLEAN_AUCTIONS, RAW_AUCTIONS, WEEKLY_SERIES
from .eval.backtest import rolling_backtest
from .eval.baselines import Momentum, SeasonalNaive
from .eval.intervals import forecast_table, walk_forward_quantiles
from .eval.metrics import metrics
from .eval.results import write_results
from .models import get_models
from .models.statistical import StatisticalForecaster


def _evaluation_models(model_names, legacy):
    if legacy:
        return get_models(model_names or config.DEFAULT_MODELS)
    names = model_names or [*config.DEFAULT_MODELS, *config.EVALUATION_BASELINES]
    names = list(dict.fromkeys(["naive", *names]))
    baselines = {baseline.name: baseline for baseline in (SeasonalNaive, Momentum)}
    models = {
        model.name: model
        for model in get_models([name for name in names if name not in baselines])
    }
    return [baselines[name]() if name in baselines else models[name] for name in names]


def _evaluate(weekly, models, step, legacy, verbose):
    windows = (
        {"recent_3y": config.BACKTEST_WINDOWS["recent_3y"]}
        if legacy
        else config.BACKTEST_WINDOWS
    )
    backtests, scores = {}, []
    for name, settings in windows.items():
        prefix = "backtest" if legacy else f"backtest ({name})"

        def progress(k, n):
            print(f"\r{prefix}: origin {k}/{n}", end="", flush=True)

        bt = rolling_backtest(
            weekly,
            models,
            step=step,
            progress=progress if verbose else None,
            **settings,
        )
        if verbose:
            print()
        if not legacy:
            bt = walk_forward_quantiles(bt)
        backtests[name] = bt
        scores.append(metrics(bt, weekly=weekly, legacy=legacy).assign(window=name))
    return backtests, scores


def run(
    raw_path=config.RAW_FILE,
    model_names=None,
    step=config.BACKTEST_STEP,
    verbose=True,
    *,
    legacy=None,
):
    legacy = config.LEGACY if legacy is None else legacy
    models = _evaluation_models(model_names, legacy)
    model_names = [model.name for model in models]
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    raw, repairs = load_raw_with_repairs(raw_path)
    RAW_AUCTIONS.validate(raw)
    clean = clean_auctions(raw)
    CLEAN_AUCTIONS.validate(clean)
    daily, weekly = daily_series(clean), weekly_series(clean)
    WEEKLY_SERIES.validate(weekly)
    clean.to_csv(config.PROCESSED_DIR / "auctions_clean.csv", index=False)
    daily.to_csv(config.PROCESSED_DIR / "daily.csv")
    weekly.to_csv(config.PROCESSED_DIR / "weekly.csv")
    report = build_quality_report(raw, clean, weekly, repairs)
    write_quality_report(report, config.ARTIFACT_DIR / "data_quality.csv")
    if verbose:
        print(
            f"data   : {len(raw):,} raw rows -> {len(clean):,} clean; weekly series {len(weekly)} weeks "
            f"({weekly.index[0]:%Y-%m-%d} .. {weekly.index[-1]:%Y-%m-%d}), {int(weekly['imputed'].sum())} imputed"
        )

    backtests, scores = _evaluate(weekly, models, step, legacy, verbose)
    recent = backtests["recent_3y"]
    reported = pd.concat(scores, ignore_index=True)
    if legacy:
        bt, mets = recent, reported.drop(columns="window")
    else:
        bt = pd.concat(
            [frame.assign(window=name) for name, frame in backtests.items()],
            ignore_index=True,
        )
        mets = reported
    fc = forecast_table(weekly, models, recent)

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
    run_id = write_results(
        config.RESULTS_DIR,
        reported,
        list(dict.fromkeys(model_names)),
        {
            "legacy": legacy,
            "data_through": meta["data_through"],
            "windows": {name: config.BACKTEST_WINDOWS[name] for name in backtests},
            "step": step,
            "horizon": config.HORIZON,
            "min_train_weeks": config.MIN_TRAIN_WEEKS,
        },
        meta["generated_at"],
        model_parameters={
            model.name: model.trial_parameters
            for model in models
            if isinstance(model, StatisticalForecaster)
        },
    )
    if not legacy:
        meta.update(run_id=run_id, windows=list(backtests))
    (config.ARTIFACT_DIR / "meta.json").write_text(json.dumps(meta, indent=2))
    if verbose:
        print(f"metrics: {config.RESULTS_DIR / 'metrics' / (run_id + '.csv')}")
        print(f"done in {time.time() - t0:.0f}s -> {config.ARTIFACT_DIR}")
    return weekly, bt, mets, fc


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--raw", default=str(config.RAW_FILE))
    ap.add_argument(
        "--models", nargs="+", help="choose models instead of the mode's defaults"
    )
    ap.add_argument(
        "--fast", action="store_true", help="backtest every 8 weeks instead of 4"
    )
    ap.add_argument(
        "--legacy",
        action="store_true",
        default=config.LEGACY,
        help="reproduce the original backtest and artifact formats",
    )
    a = ap.parse_args()
    run(a.raw, a.models, step=8 if a.fast else config.BACKTEST_STEP, legacy=a.legacy)


if __name__ == "__main__":
    main()
