"""Score forecast errors by model and horizon."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import binomtest, t

from .. import config
from .intervals import QUANTILES


def _point_metrics(bt: pd.DataFrame) -> pd.DataFrame:
    """Original metric definitions and column order for legacy reproduction."""
    b = bt.assign(
        err=lambda d: d["actual_change"] - d["pred_change"],
        pred_price=lambda d: np.exp(d["last_logp"] + d["pred_change"]),
        act_price=lambda d: np.exp(d["last_logp"] + d["actual_change"]),
    )
    b["ape"] = (b["pred_price"] - b["act_price"]).abs() / b["act_price"]
    b["hit"] = (np.sign(b["pred_change"]) == np.sign(b["actual_change"])).astype(float)
    b.loc[b["pred_change"] == 0, "hit"] = np.nan  # no call made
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


def diebold_mariano(loss_difference: np.ndarray, horizon: int) -> tuple[float, float]:
    """Return the HLN statistic and two-sided p-value for origin-ordered paired losses."""
    if horizon < 1:
        raise ValueError("horizon must be at least 1")
    d = np.asarray(loss_difference, dtype=float)
    n = len(d)
    if n <= horizon or not np.isfinite(d).all():
        return np.nan, np.nan

    mean = d.mean()
    centered = d - mean
    long_run_variance = np.dot(centered, centered) / n
    for lag in range(1, horizon):
        autocovariance = np.dot(centered[lag:], centered[:-lag]) / n
        long_run_variance += 2 * (1 - lag / horizon) * autocovariance
    if long_run_variance <= 0:
        return np.nan, np.nan

    correction = np.sqrt((n - horizon) * (n - horizon + 1)) / n
    statistic = float(correction * mean / np.sqrt(long_run_variance / n))
    return statistic, float(2 * t.sf(abs(statistic), df=n - 1))


def _directional_metrics(group: pd.DataFrame) -> dict:
    calls = group.loc[group["pred_change"].ne(0)]
    n = len(calls)
    if not n:
        return {"dir_n": 0, "dir_baseline_rate": np.nan, "dir_binom_pvalue": np.nan}
    actual = np.sign(calls["actual_change"])
    hits = int(actual.eq(np.sign(calls["pred_change"])).sum())
    baseline = max(actual.gt(0).mean(), actual.lt(0).mean())
    return {
        "dir_n": n,
        "dir_baseline_rate": baseline,
        "dir_binom_pvalue": binomtest(
            hits, n, p=baseline, alternative="two-sided"
        ).pvalue,
    }


def _quantile_metrics(group: pd.DataFrame) -> dict:
    predictions = group.reindex(columns=list(QUANTILES))
    actual = group["actual_change"]
    scores = {}
    for column, quantile in QUANTILES.items():
        error = actual - predictions[column]
        scores[f"pinball_{column}"] = np.maximum(
            quantile * error, (quantile - 1) * error
        ).mean()

    bounded = predictions[["q10", "q90"]].notna().all(axis=1)
    covered = actual.between(predictions["q10"], predictions["q90"])
    return {
        **scores,
        "interval_n": int(bounded.sum()),
        "coverage_80": covered.loc[bounded].mean(),
    }


def metrics(
    bt: pd.DataFrame,
    *,
    weekly: pd.DataFrame | None = None,
    legacy: bool = config.LEGACY,
) -> pd.DataFrame:
    """Score a single evaluation window, comparing each model to naive on matched outcomes."""
    if weekly is not None:
        observed = weekly.index[~weekly["imputed"]]
        bt = bt.loc[bt["origin"].isin(observed) & bt["target_week"].isin(observed)]
    if legacy:
        return _point_metrics(bt)

    if not bt.empty:
        bt = bt.loc[
            np.isfinite(bt[["pred_change", "actual_change", "last_logp"]]).all(axis=1)
        ]
    point = _point_metrics(bt)
    keys = ["h", "origin", "target_week"]
    naive = bt.loc[bt["model"].eq("naive"), [*keys, "pred_change"]].rename(
        columns={"pred_change": "naive_pred"}
    )
    extra = []
    for (model, horizon), group in bt.groupby(["model", "h"]):
        paired = group.merge(naive, on=keys, validate="one_to_one").sort_values(
            "origin"
        )
        model_loss = (paired["actual_change"] - paired["pred_change"]).abs()
        naive_loss = (paired["actual_change"] - paired["naive_pred"]).abs()
        denominator = naive_loss.mean()
        mase = model_loss.mean() / denominator if denominator > 0 else np.nan
        statistic, pvalue = diebold_mariano(
            (model_loss - naive_loss).to_numpy(), horizon
        )
        extra.append(
            {
                "model": model,
                "h": horizon,
                "mase": mase,
                "dm_n": len(paired),
                "dm_stat": statistic,
                "dm_pvalue": pvalue,
                **_quantile_metrics(group),
                **_directional_metrics(group),
            }
        )
    columns = [
        "model",
        "h",
        "mase",
        "dm_n",
        "dm_stat",
        "dm_pvalue",
        "pinball_q10",
        "pinball_q50",
        "pinball_q90",
        "interval_n",
        "coverage_80",
        "dir_n",
        "dir_baseline_rate",
        "dir_binom_pvalue",
    ]
    result = point.merge(pd.DataFrame(extra, columns=columns), on=["model", "h"])
    result["skill_vs_naive"] = 1 - result["mase"]
    return result
