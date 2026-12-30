"""Causal arrival pressure on the completed Sunday grid."""

import numpy as np
import pandas as pd

ARRIVALS_FEATURE = "arrivals_4v26"
ARRIVALS_WINDOWS = ((4, 2), (26, 13))


def arrivals_features(weekly: pd.DataFrame) -> pd.DataFrame:
    """Use finite, strictly positive arrivals from observed weeks only."""
    qty = weekly["qty_arrived"]
    observed = weekly["imputed"].eq(False)
    valid = qty.where(observed & np.isfinite(qty) & qty.gt(0))
    short, long = (
        valid.rolling(f"{weeks * 7}D", min_periods=minimum).mean()
        for weeks, minimum in ARRIVALS_WINDOWS
    )
    pressure = (np.log(short) - np.log(long)).where(observed)
    return pressure.replace([np.inf, -np.inf], np.nan).to_frame(ARRIVALS_FEATURE)
