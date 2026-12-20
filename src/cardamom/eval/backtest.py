"""Rolling-origin (expanding window) backtest and error statistics.

At each origin the models see only data up to that week, forecast 1..H weeks ahead,
and are scored against what actually happened. This is the honest way to judge a
forecaster: no future data, no shuffled cross-validation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config
from ..models.base import Forecaster
from .intervals import QUANTILES


def backtest_start(
    weekly,
    n_weeks=config.BACKTEST_WEEKS,
    min_train=config.MIN_TRAIN_WEEKS,
    *,
    start_at=None,
):
    if start_at is not None:
        first = weekly.index.searchsorted(pd.Timestamp(start_at))
    else:
        first = len(weekly) - 1 - n_weeks
    return max(min_train, first)


def rolling_backtest(
    weekly: pd.DataFrame,
    models: list[Forecaster],
    horizon: int = config.HORIZON,
    n_weeks: int = config.BACKTEST_WEEKS,
    step: int = config.BACKTEST_STEP,
    min_train: int = config.MIN_TRAIN_WEEKS,
    progress=None,
    *,
    start_at: str | None = None,
    native_quantiles: bool = False,
) -> pd.DataFrame:
    """Long frame: one row per (origin, horizon, model)."""
    lp = np.log(weekly["price"].to_numpy())
    imputed = weekly["imputed"].to_numpy()
    n = len(weekly)
    first = backtest_start(weekly, n_weeks, min_train, start_at=start_at)
    origins = list(range(first, n - 1, step))
    quantile_models = {
        m.name: m.predict_quantile_paths
        for m in models
        if native_quantiles and hasattr(m, "predict_quantile_paths")
    }
    rows = []
    for k, i in enumerate(origins):
        if imputed[i]:
            if progress:
                progress(k + 1, len(origins))
            continue
        hist = weekly.iloc[: i + 1]
        quantiles = {
            name: predict(hist, horizon) for name, predict in quantile_models.items()
        }
        paths = {
            m.name: quantiles[m.name][:, 1]
            if m.name in quantiles
            else m.predict_path(hist, horizon)
            for m in models
        }
        for h in range(1, horizon + 1):
            j = i + h
            if j >= n or imputed[j]:
                continue
            actual = lp[j] - lp[i]
            for name, path in paths.items():
                row = (
                    weekly.index[i],
                    weekly.index[j],
                    h,
                    name,
                    float(path[h - 1]),
                    float(actual),
                    float(lp[i]),
                )
                if quantile_models:
                    row += (
                        tuple(quantiles[name][h - 1])
                        if name in quantiles
                        else (np.nan,) * len(QUANTILES)
                    )
                rows.append(row)
        if progress:
            progress(k + 1, len(origins))
    return pd.DataFrame(
        rows,
        columns=[
            "origin",
            "target_week",
            "h",
            "model",
            "pred_change",
            "actual_change",
            "last_logp",
            *(QUANTILES if quantile_models else ()),
        ],
    )
