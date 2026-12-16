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
) -> pd.DataFrame:
    """Long frame: one row per (origin, horizon, model)."""
    lp = np.log(weekly["price"].to_numpy())
    imputed = weekly["imputed"].to_numpy()
    n = len(weekly)
    window_start = n - 1 - n_weeks
    if start_at is not None:
        window_start = weekly.index.searchsorted(pd.Timestamp(start_at))
    first = max(min_train, window_start)
    origins = list(range(first, n - 1, step))
    rows = []
    for k, i in enumerate(origins):
        hist = weekly.iloc[: i + 1]
        paths = {m.name: m.predict_path(hist, horizon) for m in models}
        for h in range(1, horizon + 1):
            j = i + h
            if j >= n or imputed[j] or imputed[i]:
                continue
            actual = lp[j] - lp[i]
            for name, path in paths.items():
                rows.append(
                    (
                        weekly.index[i],
                        weekly.index[j],
                        h,
                        name,
                        float(path[h - 1]),
                        float(actual),
                        float(lp[i]),
                    )
                )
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
        ],
    )
