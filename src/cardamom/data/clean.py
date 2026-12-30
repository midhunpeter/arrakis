"""Load, clean and aggregate the Indian Spices Board small-cardamom auction export."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config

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


def _load_short_names() -> dict[str, str]:
    path = Path(__file__).with_name("auctioneers.csv")
    if not path.is_file():
        path = config.ROOT / "data" / "reference" / "auctioneers.csv"
    with path.open(newline="", encoding="utf-8") as file:
        return {
            row["auctioneer_raw"]: row["auctioneer"] for row in csv.DictReader(file)
        }


SHORT_NAMES = _load_short_names()


def load_raw(path: str | Path = config.RAW_FILE) -> pd.DataFrame:
    """Load auctions as a DataFrame with standard column names.

    * `.xlsx/.xls/.csv`: a previously converted export (columns named as on the site)
    * anything else    : the raw data-URI/HTML export saved from the site (canonical input);
                         malformed numbers are repaired by `ingest.parse_export`
    """
    df, _ = load_raw_with_repairs(path)
    return df


def load_raw_with_repairs(
    path: str | Path = config.RAW_FILE, *, store_path: Path | None = None
) -> tuple[pd.DataFrame, list[dict]]:
    """Load auctions and retain any field repairs made by the export parser."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in {".xlsx", ".xls", ".csv"}:
        df = pd.read_excel(p, sheet_name=0) if suffix != ".csv" else pd.read_csv(p)
        df = df.rename(columns=RENAME)
        missing = set(RENAME.values()) - set(df.columns)
        if missing:
            raise ValueError(f"Missing expected columns: {sorted(missing)}")
        df["date"] = pd.to_datetime(df["date"])
        return df[list(RENAME.values())], []
    from ..ingest import parse_export

    raw, repairs = parse_export(p)
    if store_path is None:
        if p.resolve() != config.RAW_FILE.resolve():
            return raw, repairs
        store_path = config.RAW_STORE_DIR

    from ..ingest.listing import REPAIRS_COLUMN
    from ..ingest.store import read_store

    additions = read_store(store_path)
    if additions.empty:
        return raw, repairs
    for row, (date, auctioneer, details) in enumerate(
        additions[["date", "auctioneer", REPAIRS_COLUMN]].itertuples(
            index=False, name=None
        ),
        start=len(raw) + 2,
    ):
        if pd.notna(details):
            repairs.extend(
                {
                    "row": row,
                    "date": date.date().isoformat(),
                    "auctioneer": auctioneer,
                    **repair,
                }
                for repair in json.loads(details)
            )
    return pd.concat([raw, additions[raw.columns]], ignore_index=True), repairs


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
    out["auctioneer"] = (
        out["auctioneer_raw"].map(SHORT_NAMES).fillna(out["auctioneer_raw"])
    )
    for c in ["lots", "qty_arrived", "qty_sold", "price_max", "price_min", "price_avg"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["valid"] = (out["price_avg"] > 0) & (out["qty_sold"] > 0)
    arrived = out["qty_arrived"].where(out["qty_arrived"] > 0)
    out["weight"] = np.where(
        out["valid"], np.minimum(out["qty_sold"], arrived.fillna(out["qty_sold"])), 0.0
    )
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
