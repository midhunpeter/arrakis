import numpy as np
import pandas as pd


def synthetic_weekly(n=260, seed=0, imputed_at=(), start="2016-01-03"):
    idx = pd.date_range(start, periods=n, freq="W-SUN")
    rng = np.random.default_rng(seed)
    price = 1000 * np.exp(np.cumsum(rng.normal(0, 0.03, n)))
    qty = rng.uniform(1e4, 5e4, n)
    df = pd.DataFrame(
        {
            "price": price,
            "price_max": price * 1.1,
            "price_min": price * 0.9,
            "qty_sold": qty,
            "qty_arrived": qty * 1.1,
            "n_auctions": 5,
            "imputed": False,
        },
        index=idx,
    )
    for i in imputed_at:
        df.iloc[i, df.columns.get_loc("imputed")] = True
    df.index.name = "week_end"
    return df


def auction_rows(rows):
    """rows: (date, auctioneer, lots, arrived, sold, max, min, avg)"""
    return pd.DataFrame(
        rows,
        columns=[
            "date",
            "auctioneer",
            "lots",
            "qty_arrived",
            "qty_sold",
            "price_max",
            "price_min",
            "price_avg",
        ],
    ).assign(date=lambda d: pd.to_datetime(d["date"]))
