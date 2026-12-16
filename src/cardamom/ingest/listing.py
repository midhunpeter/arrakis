"""Parse the auction table and pagination captured in the saved listing pages."""

import json
import math
import re
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser

import pandas as pd

from .parse import COLUMNS, NUMERIC, repair_number

HEADER = (
    "Sno",
    "Date of Auction",
    "Auctioneer",
    "No.of Lots",
    "Total Qty Arrived (Kgs)",
    "Qty Sold (Kgs)",
    "MaxPrice (Rs./Kg)",
    "MinPrice (Rs./Kg)",
    "Avg.Price (Rs./Kg)",
)
SUMMARY = re.compile(
    r"Page (\d+) of (\d+) pages \(displaying (\d+)-(\d+) of (\d+) results\)"
)
REPAIRS_COLUMN = "parser_repairs"


class LayoutError(ValueError):
    """The archive response does not match the captured listing format."""


@dataclass(frozen=True)
class ListingPage:
    rows: pd.DataFrame
    first_row: int
    last_row: int
    total_rows: int
    has_next: bool


class _ListingHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.containers = 0
        self.depth = 0
        self.summary_depth = 0
        self.summary = []
        self.tables = 0
        self.in_table = False
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div" and attrs.get("id") == "table-conatainer":
            self.containers += 1
            self.depth = 1
        elif tag == "div" and self.depth:
            self.depth += 1
            if "text-warning" in (attrs.get("class") or "").split():
                self.summary_depth = self.depth
        elif self.depth and tag == "table":
            self.tables += 1
            self.in_table = True
        elif self.in_table and tag == "tr":
            if self.row is not None:
                raise LayoutError("Unclosed auction table row")
            self.row = []
        elif self.row is not None and tag in {"td", "th"}:
            if self.cell is not None:
                raise LayoutError("Unclosed auction table cell")
            self.cell = []

    def handle_endtag(self, tag):
        if self.depth and tag == "div":
            if self.depth == self.summary_depth:
                self.summary_depth = 0
            self.depth -= 1
        elif self.in_table and tag == "table":
            if self.row is not None:
                raise LayoutError("Auction table ended inside a row")
            self.in_table = False
        elif self.row is not None and tag == "tr":
            if self.cell is not None:
                raise LayoutError("Auction row ended inside a cell")
            self.rows.append(self.row)
            self.row = None
        elif self.cell is not None and tag in {"td", "th"}:
            self.row.append("".join(self.cell).strip())
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.summary_depth:
            self.summary.append(data)


def parse_page(html: str, page_number: int) -> ListingPage:
    """Parse a complete listing page, failing before any rows can be written."""
    parser = _ListingHTML()
    parser.feed(html)
    parser.close()
    if (
        parser.containers != 1
        or parser.tables != 1
        or parser.in_table
        or not parser.rows
        or tuple(" ".join(cell.split()) for cell in parser.rows[0]) != HEADER
    ):
        raise LayoutError(
            "Expected the small-cardamom auction table and its original headers"
        )

    summary = SUMMARY.fullmatch(" ".join("".join(parser.summary).split()))
    if summary is None:
        raise LayoutError("Missing or unrecognized auction pagination summary")
    number, last_page, first, last, total = map(int, summary.groups())
    if (
        number != page_number
        or not 1 <= number <= last_page
        or not 1 <= first <= last <= total
        or last - first + 1 != len(parser.rows) - 1
        or (last == total) != (number == last_page)
    ):
        raise LayoutError("Auction page number or row count disagrees with pagination")

    records = []
    for serial, cells in enumerate(parser.rows[1:], start=first):
        if len(cells) != len(HEADER) or cells[0] != str(serial) or not cells[2]:
            raise LayoutError(
                f"Auction row {serial} has unexpected cells or serial number"
            )
        try:
            date = datetime.strptime(cells[1], "%d-%b-%Y")
        except ValueError as error:
            raise LayoutError(f"Auction row {serial} has an invalid date") from error
        record = {"date": date, "auctioneer": cells[2]}
        repairs = []
        for field, original in zip(NUMERIC, cells[3:], strict=True):
            value, repaired = repair_number(original)
            if original and not math.isfinite(value):
                raise LayoutError(f"Auction row {serial} has an invalid {field} value")
            record[field] = value
            if repaired:
                repairs.append({"field": field, "original": original, "value": value})
        record[REPAIRS_COLUMN] = json.dumps(repairs) if repairs else None
        records.append(record)
    rows = pd.DataFrame.from_records(records, columns=[*COLUMNS, REPAIRS_COLUMN])
    if not rows["date"].is_monotonic_decreasing:
        raise LayoutError("Auction rows are out of newest-first order")
    return ListingPage(rows, first, last, total, number < last_page)
