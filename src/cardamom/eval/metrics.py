"""Score forecast errors by model and horizon."""

from __future__ import annotations

import numpy as np
import pandas as pd


def metrics(bt: pd.DataFrame) -> pd.DataFrame:
    """Per model and horizon: error, skill vs naive, directional accuracy."""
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
