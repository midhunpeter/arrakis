"""Summaries and filtered views of the published data-quality report."""

import pandas as pd

REPORT_COLUMNS = {
    "summary": ["metric", "value"],
    "repairs": ["row", "date", "auctioneer", "field", "original", "value"],
    "imputed_ranges": ["first_date", "last_date", "weeks"],
    "auctioneers": [
        "auctioneer",
        "auctioneer_raw",
        "first_date",
        "last_date",
        "row_count",
        "status",
    ],
}
FILTER_FIELDS = {"summary": "metric", "repairs": "field", "auctioneers": "status"}


def quality_report_view(
    report: pd.DataFrame, section: str, filter_value: str | None = None
) -> pd.DataFrame:
    rows = report.loc[report["section"].eq(section), REPORT_COLUMNS[section]]
    if filter_value is not None:
        return rows.loc[rows[FILTER_FIELDS[section]].eq(filter_value)]
    return rows


def quality_totals(
    report: pd.DataFrame, weekly: pd.DataFrame
) -> tuple[int, pd.DataFrame]:
    """Count individual repaired fields and list the interpolated weekly observations."""
    repaired_values = int(report["section"].eq("repairs").sum())
    imputed_weeks = weekly.loc[weekly["imputed"], ["price"]].reset_index()
    return repaired_values, imputed_weeks
