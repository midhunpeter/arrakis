"""Estimate empirical residual intervals and construct the latest forecast table."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config
from ..models.base import Forecaster


def residual_quantiles(bt: pd.DataFrame, interval=config.INTERVAL) -> pd.DataFrame:
    """Empirical quantiles of (actual - predicted) log change, per model and horizon."""
    r = bt.assign(err=bt["actual_change"] - bt["pred_change"])
    g = r.groupby(["model", "h"])["err"]
    return pd.DataFrame(
        {
            "q_lo": g.quantile(interval[0]),
            "q_hi": g.quantile(interval[1]),
            "q50": g.median(),
        }
    ).reset_index()


def forecast_table(
    weekly: pd.DataFrame,
    models: list[Forecaster],
    bt: pd.DataFrame,
    horizon: int = config.HORIZON,
    interval=config.INTERVAL,
) -> pd.DataFrame:
    """Forecast from the latest week: median path, prediction interval, P(price up).

    Intervals and P(up) come from the model's own backtest residuals at that horizon
    (an empirical, distribution-free approach), so a model that was wrong a lot in
    the backtest gets a wide band.
    """
    rq = residual_quantiles(bt, interval).set_index(["model", "h"])
    err = (
        bt.assign(err=bt["actual_change"] - bt["pred_change"])
        .groupby(["model", "h"])["err"]
        .apply(np.array)
    )
    p0 = float(weekly["price"].iloc[-1])
    last = weekly.index[-1]
    rows = []
    for m in models:
        path = m.predict_path(weekly, horizon)
        for h in range(1, horizon + 1):
            key = (m.name, h)
            q_lo, q_hi = (
                (rq.loc[key, "q_lo"], rq.loc[key, "q_hi"])
                if key in rq.index
                else (np.nan, np.nan)
            )
            p_up = (
                float(np.mean(path[h - 1] + err[key] > 0))
                if key in err.index
                else np.nan
            )
            rows.append(
                {
                    "model": m.name,
                    "h": h,
                    "week_end": last + pd.Timedelta(weeks=h),
                    "price_med": p0 * np.exp(path[h - 1]),
                    "price_lo": p0 * np.exp(path[h - 1] + q_lo),
                    "price_hi": p0 * np.exp(path[h - 1] + q_hi),
                    "change_pct": (np.exp(path[h - 1]) - 1) * 100,
                    "p_up": p_up,
                }
            )
    return pd.DataFrame(rows)
