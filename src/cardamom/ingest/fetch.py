"""Incrementally fetch new small-cardamom auctions from the Spices Board archive."""

import argparse
import time
from collections.abc import Callable
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

import pandas as pd

from .. import config
from .listing import LayoutError, parse_page
from .parse import COLUMNS, parse_export
from .store import STORE_COLUMNS, append_batch, read_store, row_keys

ARCHIVE_URL = (
    "https://www.indianspices.com/marketing/price/domestic/daily-price-small.html"
)
USER_AGENT = "Cardamom-Auction-Analytics/0.1 (+https://github.com/midhunpeter/arrakis)"
HARD_PAGE_CAP = 20
REQUEST_DELAY = 1.5
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class IngestionError(RuntimeError):
    """A scan could not complete and its staged rows must not be written."""


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_page(page: int) -> str:
    """GET a page with bounded retries and a delay before every follow-up request."""
    url = ARCHIVE_URL if page == 1 else f"{ARCHIVE_URL}?page={page}"
    request = Request(url, headers={"Accept": "text/html", "User-Agent": USER_AGENT})
    opener = build_opener(_RejectRedirects())
    for attempt in range(3):
        if page > 1 or attempt:
            time.sleep(REQUEST_DELAY * (2 ** max(0, attempt - 1)))
        try:
            with opener.open(request, timeout=20) as response:
                return response.read().decode(
                    response.headers.get_content_charset() or "utf-8"
                )
        except HTTPError as error:
            error.close()
            if error.code not in RETRYABLE_STATUS or attempt == 2:
                raise IngestionError(
                    f"Page {page} returned HTTP {error.code}"
                ) from error
        except (URLError, TimeoutError) as error:
            if attempt == 2:
                raise IngestionError(
                    f"Could not fetch auction page {page}: {error}"
                ) from error
        except UnicodeError as error:
            raise IngestionError(f"Could not decode auction page {page}") from error
    raise AssertionError("Retry loop must return or raise")


def discover_new(
    known: set[tuple],
    get_page: Callable[[int], str],
    max_pages: int,
    *,
    overlap_by: pd.Timestamp | None = None,
    newest_at_least: pd.Timestamp | None = None,
    as_of: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Stop once the date of the first known row has been fully scanned."""
    if not 1 <= max_pages <= HARD_PAGE_CAP:
        raise ValueError(f"max_pages must be between 1 and {HARD_PAGE_CAP}")
    records = []
    seen = set()
    overlap_date = None
    previous_date = None
    previous_serial = 0
    total_rows = None

    for number in range(1, max_pages + 1):
        try:
            page = parse_page(get_page(number), number)
        except LayoutError as error:
            raise IngestionError(
                f"Auction page {number} layout changed: {error}"
            ) from error
        first_date = page.rows["date"].iloc[0]
        if number == 1 and (
            (newest_at_least is not None and first_date < newest_at_least)
            or (as_of is not None and first_date > as_of)
        ):
            raise IngestionError("Archive newest date is outside the expected range")
        if (
            page.first_row != previous_serial + 1
            or (total_rows is not None and page.total_rows != total_rows)
            or (previous_date is not None and first_date > previous_date)
        ):
            raise IngestionError(
                f"Auction pagination changed during the scan at page {number}"
            )
        previous_serial = page.last_row
        previous_date = page.rows["date"].iloc[-1]
        total_rows = page.total_rows

        for record, key in zip(
            page.rows.to_dict("records"), row_keys(page.rows), strict=True
        ):
            date = record["date"]
            if overlap_date is not None and date < overlap_date:
                return pd.DataFrame.from_records(records, columns=STORE_COLUMNS)
            if key in known:
                if overlap_by is None or date <= overlap_by:
                    overlap_date = date
            elif key not in seen:
                records.append(record)
                seen.add(key)
        if not page.has_next:
            if overlap_date is not None:
                return pd.DataFrame.from_records(records, columns=STORE_COLUMNS)
            raise IngestionError(
                "Archive ended without reaching an auction in the seed or store"
            )
    raise IngestionError(
        f"Page cap ({max_pages}) reached before completing the overlap scan"
    )


def run(
    max_pages: int = 3,
    dry_run: bool = False,
    *,
    seed_path: Path = config.RAW_FILE,
    store_path: Path = config.RAW_STORE_DIR,
    get_page: Callable[[int], str] = fetch_page,
) -> int:
    seed, _ = parse_export(seed_path)
    known = set(row_keys(seed)) | set(row_keys(read_store(store_path)))
    rows = discover_new(known, get_page, max_pages)
    if dry_run:
        print(f"Would add {len(rows)} auction rows")
        if not rows.empty:
            print(rows[COLUMNS].to_string(index=False))
        return len(rows)
    added = append_batch(store_path, seed, rows)
    print(f"Added {added} auction rows")
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-pages",
        type=int,
        default=3,
        help=f"scan at most this many pages (1–{HARD_PAGE_CAP})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show the new rows without writing a batch",
    )
    args = parser.parse_args()
    try:
        run(args.max_pages, args.dry_run)
    except (IngestionError, ImportError, OSError, ValueError) as error:
        parser.exit(1, f"Ingestion failed: {error}\n")


if __name__ == "__main__":
    main()
