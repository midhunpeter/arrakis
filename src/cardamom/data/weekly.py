"""Build the Sunday-ending weekly price index."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config


def weekly_series(
    clean: pd.DataFrame,
    start: str = config.SERIES_START,
    freq: str = config.WEEK_FREQ,
    *,
    through: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Regular weekly market series (weeks end Sunday).

    * price    : volume-weighted average price (Rs/kg)
    * imputed  : True where the week had no auctions (COVID-era gaps); price is
                 log-linearly interpolated so the grid stays regular. Models never
                 use an imputed week as a prediction *target*.
    * A trailing week is dropped if the data stops before that week is over.
    """
    # An offline refresh can supply a closed Sunday verified by the archive scan.
    if through is not None:
        clean = clean[clean["date"].le(through)]
    v = clean[clean["valid"]].assign(pw=lambda d: d["price_avg"] * d["weight"])
    g = v.groupby(pd.Grouper(key="date", freq=freq))
    wk = pd.DataFrame(
        {
            "price": g["pw"].sum() / g["weight"].sum(),
            "price_max": g["price_max"].max(),
            "price_min": g["price_min"].min(),
            "qty_sold": g["qty_sold"].sum(),
            "qty_arrived": g["qty_arrived"].sum(),
            "n_auctions": g.size(),
        }
    )
    empty = wk["n_auctions"] == 0
    wk.loc[empty, ["price", "price_max", "price_min", "qty_sold", "qty_arrived"]] = (
        np.nan
    )

    # The input must reach the week-ending date, even if that day's rows
    # do not qualify for the price index.
    wk = wk.loc[start : (clean["date"].max() if through is None else through)].copy()
    if wk.empty or pd.isna(wk["price"].iloc[0]):
        raise ValueError(f"No auction data in the first week after {start}")
    wk["imputed"] = wk["price"].isna()
    wk["price"] = np.exp(np.log(wk["price"]).interpolate(limit_area="inside"))
    wk["n_auctions"] = wk["n_auctions"].astype(int)
    wk.index.name = "week_end"
    return wk
