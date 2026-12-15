"""Load, clean and aggregate the Indian Spices Board small-cardamom auction export."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import config

RENAME = {
    "Date of Auction": "date",
    "Auctioneer": "auctioneer",
    "No.of Lots": "lots",
    "Total Qty Arrived (Kgs)": "qty_arrived",
    "Qty Sold (Kgs)": "qty_sold",
    "MaxPrice (Rs./Kg)": "price_max",
    "MinPrice (Rs./Kg)": "price_min",
    "Avg.Price (Rs./Kg)": "price_avg",
}

# Short labels for charts (21 auctioneers appear in 2014-2026).
SHORT_NAMES = {
    "South Indian Green Cardamom Company Ltd, Kochi": "South Indian Green",
    "The Cardamom Processing & Marketing Co-Operative Society Ltd, Kumily": "CPMCS Kumily",
    "CARDAMOM GROWERSFOREVER PRIVATE LIMITED": "Growers Forever",
    "STATE TRADING CORPORATION": "State Trading Corp",
    "Green House Cardamom Mktg.India Pvt. Ltd": "Green House",
    "Mas Enterprises, Vandanmettu": "Mas Enterprises",
    "Cardamom Planters' Association, Santhanpara": "Planters' Assoc. Santhanpara",
    "IDUKKI Dist.TRADITIONAL CARDAMOM PRODUCER COMPANY Ltd": "Idukki Traditional",
    "Header Systems (India) Limited, Nedumkandam": "Header Systems",
    "SUGANDHAGIRI SPICES PROMOTERS&TRADERS Pvt Ltd": "Sugandhagiri",
    "VANDANMEDU GREEN GOLD CARDAMOM PRODUCER CoLtd": "Vandanmedu Green Gold",
    "THE CARDAMOM PLANTERS MARKETING CO-OPERATIVE SOCIETY LIMITED": "CPMC Society",
    "The Kerala Cardamom Processing and Marketing Company Limited, Thekkady": "KCPMC Thekkady",
    "Spice More Trading Company, Kumily": "Spice More",
    "Green Cardamom Trading Company": "Green Cardamom Trading",
    "SOUTH INDIAN CARDAMOM ONLINE AUCTION PRIVATE LIMITED": "SI Online Auction",
    "KOKO SPICES PRIVATE LIMITED": "Koko Spices",
    "RNS SPICES": "RNS Spices",
    "IDUKKI MAHILA CARDAMOM PRODUCER COMPANY LIMITED": "Idukki Mahila",
    "CLIMATE NATURAL SPICES PRIVATE LIMITED": "Climate Natural",
    "SPECIALITY INDIAN FOOD PARKS EXPORTS PRIVATE LIMITED": "Speciality Food Parks",
}


def load_raw(path: str | Path = config.RAW_FILE) -> pd.DataFrame:
    """Load auctions as a DataFrame with standard column names.

    * `.xlsx/.xls/.csv`: a previously converted export (columns named as on the site)
    * anything else    : the raw data-URI/HTML export saved from the site (canonical input);
                         malformed numbers are repaired by `ingest.parse_export`
    """
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in {".xlsx", ".xls", ".csv"}:
        df = pd.read_excel(p, sheet_name=0) if suffix != ".csv" else pd.read_csv(p)
        df = df.rename(columns=RENAME)
        missing = set(RENAME.values()) - set(df.columns)
        if missing:
            raise ValueError(f"Missing expected columns: {sorted(missing)}")
        df["date"] = pd.to_datetime(df["date"])
        return df[list(RENAME.values())]
    from .ingest import parse_export

    df, _repairs = parse_export(p)
    return df


def clean_auctions(df: pd.DataFrame) -> pd.DataFrame:
    """Auction-level cleaning. One row per auctioneer per auction day.

    * drops exact duplicate rows (present in the source export)
    * `valid`  : row has a positive average price and positive quantity sold
    * `weight` : sold quantity capped at arrived quantity (guards typos such as
                 511,177 kg sold vs 52,095 kg arrived); used for volume-weighted prices
    * `price_min == 0` in the source means "not recorded" -> NaN
    """
    out = df.drop_duplicates().copy()
    out["auctioneer_raw"] = out["auctioneer"].str.strip()
    out["auctioneer"] = out["auctioneer_raw"].map(SHORT_NAMES).fillna(out["auctioneer_raw"])
    for c in ["lots", "qty_arrived", "qty_sold", "price_max", "price_min", "price_avg"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["valid"] = (out["price_avg"] > 0) & (out["qty_sold"] > 0)
    arrived = out["qty_arrived"].where(out["qty_arrived"] > 0)
    out["weight"] = np.where(out["valid"], np.minimum(out["qty_sold"], arrived.fillna(out["qty_sold"])), 0.0)
    out["qty_inconsistent"] = out["qty_sold"] > out["qty_arrived"]
    out["price_min"] = out["price_min"].where(out["price_min"] > 0)
    return out.sort_values(["date", "auctioneer"]).reset_index(drop=True)


def daily_series(clean: pd.DataFrame) -> pd.DataFrame:
    """Volume-weighted market price per auction day."""
    v = clean[clean["valid"]].assign(pw=lambda d: d["price_avg"] * d["weight"])
    g = v.groupby("date")
    return pd.DataFrame(
        {
            "price": g["pw"].sum() / g["weight"].sum(),
            "price_max": g["price_max"].max(),
            "price_min": g["price_min"].min(),
            "qty_sold": g["qty_sold"].sum(),
            "qty_arrived": g["qty_arrived"].sum(),
            "n_auctions": g.size(),
        }
    )


def weekly_series(
    clean: pd.DataFrame,
    start: str = config.SERIES_START,
    freq: str = config.WEEK_FREQ,
) -> pd.DataFrame:
    """Regular weekly market series (weeks end Sunday).

    * price    : volume-weighted average price (Rs/kg)
    * imputed  : True where the week had no auctions (COVID-era gaps); price is
                 log-linearly interpolated so the grid stays regular. Models never
                 use an imputed week as a prediction *target*.
    * A trailing week is dropped if the data stops before that week is over.
    """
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
    wk.loc[empty, ["price", "price_max", "price_min", "qty_sold", "qty_arrived"]] = np.nan

    # Drop an unfinished final week (e.g. data ends on a Monday).
    last_date = v["date"].max()
    if last_date < wk.index[-1] - pd.Timedelta(days=1):
        wk = wk.iloc[:-1]

    wk = wk.loc[start:].copy()
    if wk["price"].iloc[0] != wk["price"].iloc[0]:  # NaN at the start
        raise ValueError(f"No auction data in the first week after {start}")
    wk["imputed"] = wk["price"].isna()
    wk["price"] = np.exp(np.log(wk["price"]).interpolate(limit_area="inside"))
    wk["n_auctions"] = wk["n_auctions"].astype(int)
    wk.index.name = "week_end"
    return wk
