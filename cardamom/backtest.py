"""Rolling-origin (expanding window) backtest and error statistics.

At each origin the models see only data up to that week, forecast 1..H weeks ahead,
and are scored against what actually happened. This is the honest way to judge a
forecaster: no future data, no shuffled cross-validation.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .models import Forecaster


def rolling_backtest(
    weekly: pd.DataFrame,
    models: list[Forecaster],
    horizon: int = config.HORIZON,
    n_weeks: int = config.BACKTEST_WEEKS,
    step: int = config.BACKTEST_STEP,
    min_train: int = config.MIN_TRAIN_WEEKS,
    progress=None,
) -> pd.DataFrame:
    """Long frame: one row per (origin, horizon, model)."""
    lp = np.log(weekly["price"].to_numpy())
    imputed = weekly["imputed"].to_numpy()
    n = len(weekly)
    first = max(min_train, n - 1 - n_weeks)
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
                rows.append((weekly.index[i], weekly.index[j], h, name, float(path[h - 1]), float(actual), float(lp[i])))
        if progress:
            progress(k + 1, len(origins))
    return pd.DataFrame(
        rows, columns=["origin", "target_week", "h", "model", "pred_change", "actual_change", "last_logp"]
    )


def metrics(bt: pd.DataFrame) -> pd.DataFrame:
    """Per model and horizon: error, skill vs naive, directional accuracy."""
    b = bt.assign(
        err=lambda d: d["actual_change"] - d["pred_change"],
        pred_price=lambda d: np.exp(d["last_logp"] + d["pred_change"]),
        act_price=lambda d: np.exp(d["last_logp"] + d["actual_change"]),
    )
    b["ape"] = (b["pred_price"] - b["act_price"]).abs() / b["act_price"]
    b["hit"] = (np.sign(b["pred_change"]) == np.sign(b["actual_change"])).astype(float)
    b.loc[b["pred_change"] == 0, "hit"] = np.nan          # no call made
    g = b.groupby(["model", "h"])
    m = pd.DataFrame(
        {
            "n": g.size(),
            "mae_log": g["err"].apply(lambda s: s.abs().mean()),
            "mape_pct": g["ape"].mean() * 100,
            "bias_log": g["err"].mean(),
            "dir_acc": g["hit"].mean(),
            "base_up_rate": g["actual_change"].apply(lambda s: (s > 0).mean()),
        }
    ).reset_index()
    naive = m[m["model"] == "naive"].set_index("h")["mae_log"]
    m["skill_vs_naive"] = 1 - m["mae_log"] / m["h"].map(naive)
    return m


def residual_quantiles(bt: pd.DataFrame, interval=config.INTERVAL) -> pd.DataFrame:
    """Empirical quantiles of (actual - predicted) log change, per model and horizon."""
    r = bt.assign(err=bt["actual_change"] - bt["pred_change"])
    g = r.groupby(["model", "h"])["err"]
    return pd.DataFrame({"q_lo": g.quantile(interval[0]), "q_hi": g.quantile(interval[1]), "q50": g.median()}).reset_index()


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
    err = bt.assign(err=bt["actual_change"] - bt["pred_change"]).groupby(["model", "h"])["err"].apply(np.array)
    p0 = float(weekly["price"].iloc[-1])
    last = weekly.index[-1]
    rows = []
    for m in models:
        path = m.predict_path(weekly, horizon)
        for h in range(1, horizon + 1):
            key = (m.name, h)
            q_lo, q_hi = (rq.loc[key, "q_lo"], rq.loc[key, "q_hi"]) if key in rq.index else (np.nan, np.nan)
            p_up = float(np.mean(path[h - 1] + err[key] > 0)) if key in err.index else np.nan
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
