"""Evaluate the local Chronos-Bolt Small checkpoint against naive."""

from datetime import datetime, timezone
from time import perf_counter

import numpy as np
import pandas as pd

from cardamom import config
from cardamom.eval.backtest import rolling_backtest
from cardamom.eval.intervals import walk_forward_quantiles
from cardamom.eval.metrics import metrics
from cardamom.eval.results import write_results
from cardamom.models import get_models


def main() -> None:
    weekly = pd.read_csv(
        config.PROCESSED_DIR / "weekly.csv",
        index_col="week_end",
        parse_dates=["week_end"],
    )
    naive, chronos = get_models(["naive", "chronos"])
    first = chronos.predict_quantile_paths(weekly, config.HORIZON)
    second = chronos.predict_quantile_paths(weekly, config.HORIZON)
    if not np.array_equal(first, second):
        raise RuntimeError("Chronos quantiles differ between identical inputs")
    print("Determinism: identical quantile paths on repeated input", flush=True)

    started = perf_counter()
    scores = []
    for window, settings in config.BACKTEST_WINDOWS.items():
        bt = rolling_backtest(
            weekly, [naive, chronos], native_quantiles=True, **settings
        )
        naive_rows = bt["model"].eq("naive")
        evaluated = pd.concat(
            [walk_forward_quantiles(bt.loc[naive_rows]), bt.loc[~naive_rows]],
            ignore_index=True,
        )
        scores.append(metrics(evaluated, weekly=weekly).assign(window=window))
        print(
            f"{window}: {bt['origin'].nunique()} scored origins, {len(bt)} forecasts",
            flush=True,
        )
    run_id = write_results(
        config.RESULTS_DIR,
        pd.concat(scores, ignore_index=True),
        ["chronos"],
        {
            "legacy": False,
            "data_through": str(weekly.index[-1].date()),
            "windows": config.BACKTEST_WINDOWS,
            "step": config.BACKTEST_STEP,
            "horizon": config.HORIZON,
            "min_train_weeks": config.MIN_TRAIN_WEEKS,
        },
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        model_parameters={
            "chronos": {
                "checkpoint": config.CHRONOS_MODEL_PATH.relative_to(
                    config.ROOT
                ).as_posix(),
                "device": "cpu",
                "quantiles": [0.1, 0.5, 0.9],
            }
        },
    )
    print(f"Metrics: {config.RESULTS_DIR / 'metrics' / (run_id + '.csv')}")
    print(f"Full evaluation wall-clock: {perf_counter() - started:.2f}s")


if __name__ == "__main__":
    main()
