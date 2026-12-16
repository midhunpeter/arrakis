"""Read the precomputed files used by the dashboard."""

import json

import pandas as pd

from . import config


def _load_metadata() -> dict:
    return json.loads((config.ARTIFACT_DIR / "meta.json").read_text(encoding="utf-8"))


def load_weekly_data() -> tuple[pd.DataFrame, dict]:
    weekly = pd.read_csv(
        config.PROCESSED_DIR / "weekly.csv",
        index_col="week_end",
        parse_dates=["week_end"],
    )
    if weekly.empty:
        raise ValueError("The weekly index has no rows.")
    return weekly, _load_metadata()


def load_overview_data() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    weekly, meta = load_weekly_data()
    daily = pd.read_csv(
        config.PROCESSED_DIR / "daily.csv", index_col="date", parse_dates=["date"]
    )
    return weekly, daily, meta


def load_auctioneer_data() -> tuple[pd.DataFrame, dict]:
    """Load auction rows whose short labels were assigned by the pipeline."""
    auctions = pd.read_csv(
        config.PROCESSED_DIR / "auctions_clean.csv", parse_dates=["date"]
    )
    return auctions, _load_metadata()


def load_quality_report() -> pd.DataFrame:
    return pd.read_csv(
        config.ARTIFACT_DIR / "data_quality.csv",
        dtype={
            "row": "Int64",
            "weeks": "Int64",
            "row_count": "Int64",
            "value": str,
            "original": str,
        },
        parse_dates=["date", "first_date", "last_date"],
    )
