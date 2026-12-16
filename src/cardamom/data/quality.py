"""Summarize source issues, repairs, model coverage, and auctioneers."""

import csv
from pathlib import Path

import pandas as pd

from .clean import SHORT_NAMES


def _imputed_ranges(weekly: pd.DataFrame) -> list[dict]:
    ranges = []
    imputed_dates = weekly.index[weekly["imputed"]]
    for date in imputed_dates:
        week_end = date.date()
        if ranges and (week_end - ranges[-1]["last_date"]).days == 7:
            ranges[-1]["last_date"] = week_end
            ranges[-1]["weeks"] += 1
        else:
            ranges.append({"first_date": week_end, "last_date": week_end, "weeks": 1})
    return [
        {
            "first_date": item["first_date"].isoformat(),
            "last_date": item["last_date"].isoformat(),
            "weeks": item["weeks"],
        }
        for item in ranges
    ]


def build_quality_report(
    raw: pd.DataFrame, clean: pd.DataFrame, weekly: pd.DataFrame, repairs: list[dict]
) -> dict:
    """Count issues on parsed source rows and describe deduplicated auction history."""
    auctioneers = (
        clean.groupby(["auctioneer_raw", "auctioneer"], sort=True)["date"]
        .agg(first_date="min", last_date="max", row_count="size")
        .reset_index()
    )
    for column in ("first_date", "last_date"):
        auctioneers[column] = auctioneers[column].dt.strftime("%Y-%m-%d")
    auctioneers["status"] = (
        auctioneers["auctioneer_raw"]
        .isin(SHORT_NAMES)
        .map({True: "mapped", False: "unmapped"})
    )
    return {
        "summary": {
            "raw_rows": len(raw),
            "clean_rows": len(clean),
            "duplicates_removed": len(raw) - len(clean),
            "price_min_zero_rows": int(raw["price_min"].eq(0).sum()),
            "price_min_missing_rows": int(raw["price_min"].isna().sum()),
            "qty_sold_over_arrived_rows": int(
                raw["qty_sold"].gt(raw["qty_arrived"]).sum()
            ),
            "repaired_rows": len({repair["row"] for repair in repairs}),
            "imputed_weeks": int(weekly["imputed"].sum()),
            "last_complete_week": weekly.index[-1].date().isoformat(),
        },
        "repairs": repairs,
        "imputed_ranges": _imputed_ranges(weekly),
        "auctioneers": auctioneers.to_dict(orient="records"),
    }


def write_quality_report(report: dict, path: Path) -> None:
    """Write the report's four record types using a stable CSV header."""
    fields = [
        "section",
        "metric",
        "value",
        "row",
        "date",
        "auctioneer",
        "field",
        "original",
        "first_date",
        "last_date",
        "weeks",
        "auctioneer_raw",
        "row_count",
        "status",
    ]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {"section": "summary", "metric": name, "value": value}
            for name, value in report["summary"].items()
        )
        for section in ("repairs", "imputed_ranges", "auctioneers"):
            writer.writerows({"section": section, **row} for row in report[section])
