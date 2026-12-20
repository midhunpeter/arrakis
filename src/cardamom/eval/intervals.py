"""Estimate empirical residual intervals and construct the latest forecast table."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config
from ..models.base import Forecaster

QUANTILES = {"q10": 0.1, "q50": 0.5, "q90": 0.9}


def walk_forward_quantiles(bt: pd.DataFrame) -> pd.DataFrame:
    """Add log-change quantiles using only residuals realized by each origin."""
    forecasts = bt.copy()
    for column in QUANTILES:
        forecasts[column] = np.nan
    for _, group in bt.groupby(["model", "h"], sort=False):
        past = group.sort_values("target_week")
        residuals = (past["actual_change"] - past["pred_change"]).to_numpy()
        available = past["target_week"].searchsorted(group["origin"], side="right")
        for row, prediction, count in zip(
            group.index, group["pred_change"], available, strict=True
        ):
            errors = residuals[:count]
            errors = errors[np.isfinite(errors)]
            if len(errors):
                forecasts.loc[row, list(QUANTILES)] = prediction + np.quantile(
                    errors, list(QUANTILES.values())
                )
    return forecasts


def residual_quantiles(bt: pd.DataFrame, interval=config.INTERVAL) -> pd.DataFrame:
    """Empirical quantiles of (actual - predicted) log change, per model and horizon."""
    if bt.empty:
        return bt[["model", "h"]].assign(q_lo=np.nan, q_hi=np.nan, q50=np.nan)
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


def split_calibrated_backtest(
    test: pd.DataFrame, calibration: pd.DataFrame
) -> pd.DataFrame:
    """Apply frozen empirical residual quantiles to held-out point forecasts."""
    if (
        not test.empty
        and not calibration.empty
        and calibration["target_week"].max() >= test["origin"].min()
    ):
        raise ValueError("Calibration targets must precede every test origin")
    residuals = residual_quantiles(calibration).rename(
        columns={"q_lo": "q10", "q_hi": "q90"}
    )
    scored = test.merge(
        residuals, how="left", on=["model", "h"], validate="many_to_one"
    )
    scored[list(QUANTILES)] = scored[list(QUANTILES)].add(scored["pred_change"], axis=0)
    return scored


def split_forecast_table(
    weekly: pd.DataFrame, models: list[Forecaster], calibration: pd.DataFrame
) -> pd.DataFrame:
    """Serve the calibrated risk band and a 95% Wilson range for P(price up)."""
    forecast = forecast_table(weekly, models, calibration)
    medians = residual_quantiles(calibration).set_index(["model", "h"])["q50"]
    counts = calibration.groupby(["model", "h"]).size().rename("calibration_n")
    forecast = forecast.join(counts, on=["model", "h"])
    offset = forecast.join(medians, on=["model", "h"])["q50"]
    n = forecast["calibration_n"]
    p = forecast["p_up"]
    z = 1.959963984540054
    denominator = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denominator
    radius = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denominator
    return forecast.assign(
        price_q50=forecast["price_med"] * np.exp(offset),
        p_up_lo=(center - radius).clip(lower=0),
        p_up_hi=(center + radius).clip(upper=1),
    )
