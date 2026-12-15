"""Leak-free features. Every feature at week t uses data up to and including week t only."""
from __future__ import annotations

import numpy as np
import pandas as pd

RET_LAGS = (1, 2, 4, 8, 13, 26, 52)


def build_features(w: pd.DataFrame) -> pd.DataFrame:
    lp = np.log(w["price"])
    r1 = lp.diff()
    f = pd.DataFrame(index=w.index)

    for k in RET_LAGS:                                   # momentum over several windows
        f[f"ret_{k}w"] = lp - lp.shift(k)
    for k in (1, 2, 3):                                  # short-term autocorrelation
        f[f"ret1_lag{k}"] = r1.shift(k)

    f["vol_4w"] = r1.rolling(4).std()                    # realised volatility
    f["vol_13w"] = r1.rolling(13).std()

    for k in (8, 26, 52):                                # mean-reversion pull
        f[f"dev_ma{k}"] = lp - lp.rolling(k).mean()
    lo = lp.rolling(52, min_periods=26).min()
    hi = lp.rolling(52, min_periods=26).max()
    f["pos_52w"] = (lp - lo) / (hi - lo).replace(0, np.nan)

    qs = w["qty_sold"]                                   # supply pressure (arrivals)
    f["supply_4v26"] = np.log(qs.rolling(4, min_periods=2).mean() / qs.rolling(26, min_periods=13).mean())

    woy = w.index.isocalendar().week.astype(float).to_numpy()   # annual seasonality
    f["woy_sin"] = np.sin(2 * np.pi * woy / 52.18)
    f["woy_cos"] = np.cos(2 * np.pi * woy / 52.18)
    return f.replace([np.inf, -np.inf], np.nan)
