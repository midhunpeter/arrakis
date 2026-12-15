"""Parse the raw 'Export to Excel' payload from the Indian Spices Board price page.

The site's export button produces a `data:application/vnd.ms-excel;base64,...` URI that
decodes to an HTML <table> (not a real Excel file). The whole history comes in one
payload, newest auction first. This module turns that payload into a DataFrame and
repairs the malformed numbers found in it, logging every repair.

Known number problems in the source (all handled by `repair_number`):
  * thousands separators           "64,999.9"     -> 64999.9   (normal, not logged)
  * whitespace/tab inside a number "4111\t.00"    -> 4111.0    (logged)
  * doubled / trailing dots        "3666..00", "589.00.."  -> 3666.0, 589.0 (logged)
  * two decimal parts              "3169.59.00"   -> 3169.59   (logged; first part kept)
"""

from __future__ import annotations

import base64
import html
import re
from pathlib import Path

import numpy as np
import pandas as pd

NUMERIC = ["lots", "qty_arrived", "qty_sold", "price_max", "price_min", "price_avg"]
COLUMNS = ["date", "auctioneer"] + NUMERIC


def repair_number(text: str | None) -> tuple[float, bool]:
    """Return (value, repaired). `repaired` is True only for genuinely malformed input;
    NaN is returned for blanks (repaired=False) or hopeless text (repaired=True)."""
    s0 = (text or "").strip()
    if s0 == "":
        return np.nan, False
    flagged = bool(re.search(r"\s", s0))
    s = re.sub(r"[,\s]", "", s0)
    try:
        return float(s), flagged
    except ValueError:
        pass
    s2 = re.sub(r"\.{2,}", ".", s).rstrip(".")
    try:
        return float(s2), True
    except ValueError:
        pass
    m = re.fullmatch(r"(\d+\.\d+)\.\d*", s2)
    if m:
        return float(m.group(1)), True
    return np.nan, True


def _html_from_payload(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("data:"):
        b64 = raw.split(",", 1)[1]
        return base64.b64decode(b64 + "=" * (-len(b64) % 4)).decode("utf-8", "replace")
    return raw  # already HTML


def parse_export(source: str | Path) -> tuple[pd.DataFrame, list[dict]]:
    """Parse a data-URI/HTML export file (path) or payload (str of HTML / data URI).

    Returns (dataframe with standard column names, list of repair records).
    """
    text = (
        Path(source).read_text(encoding="ascii", errors="replace")
        if _is_path(source)
        else str(source)
    )
    doc = _html_from_payload(text)
    rows = re.findall(r"<tr>(.*?)</tr>", doc, flags=re.S)
    cells = [
        [
            html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
            for c in re.findall(r"<td[^>]*>(.*?)</td>", r, flags=re.S)
        ]
        for r in rows
    ]
    if not cells or len(cells[0]) != len(COLUMNS):
        raise ValueError(
            "Unexpected export layout: header row not found or wrong column count"
        )
    records, repairs = [], []
    for i, r in enumerate(cells[1:], start=2):
        if len(r) != len(COLUMNS):
            raise ValueError(f"Row {i}: expected {len(COLUMNS)} cells, got {len(r)}")
        rec = {"date": r[0], "auctioneer": r[1]}
        for name, txt in zip(NUMERIC, r[2:]):
            val, repaired = repair_number(txt)
            rec[name] = val
            if repaired:
                repairs.append(
                    {
                        "row": i,
                        "date": r[0],
                        "auctioneer": r[1],
                        "field": name,
                        "original": txt,
                        "value": val,
                    }
                )
        records.append(rec)
    df = pd.DataFrame.from_records(records, columns=COLUMNS)
    df["date"] = pd.to_datetime(df["date"])
    return df, repairs


def _is_path(x) -> bool:
    if isinstance(x, Path):
        return True
    return (
        isinstance(x, str)
        and len(x) < 1024
        and "\n" not in x
        and not x.lstrip().startswith(("data:", "<"))
        and Path(x).exists()
    )
