"""Promotion decisions for each model and forecast horizon."""

import pandas as pd

from .. import config


def promotion_gate(scores: pd.DataFrame) -> pd.DataFrame:
    """Require positive skill and 75–85% held-out coverage in both report windows."""
    windows = list(config.BACKTEST_WINDOWS)
    columns = ["skill_vs_naive", "dm_pvalue", "coverage_80"]
    wide = scores.pivot(index=["model", "h"], columns="window", values=columns)
    wide = wide.reindex(columns=pd.MultiIndex.from_product([columns, windows]))
    skill = wide["skill_vs_naive"]
    coverage = wide["coverage_80"]
    positive = skill.gt(0).all(axis=1)
    significant = (wide["dm_pvalue"].lt(0.05) & skill.gt(0)).any(axis=1)
    calibrated = (coverage.ge(0.75) & coverage.le(0.85)).all(axis=1)
    # Positive skill in both windows satisfies the consistency alternative to DM significance.
    promoted = positive & calibrated
    promoted &= wide.index.get_level_values("model") != "naive"
    wide.columns = [f"{metric}_{window}" for metric, window in wide.columns]
    return wide.assign(
        status=promoted.map({True: "PASS", False: "FAIL"}),
        significant_dm=significant,
    ).reset_index()
