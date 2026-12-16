from email.message import Message
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError

import pandas as pd
import pytest

from cardamom import config
from cardamom.data.clean import load_raw_with_repairs
from cardamom.ingest import fetch
from cardamom.ingest.listing import LayoutError, parse_page
from cardamom.ingest.store import append_batch, read_store, row_keys

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def archive():
    return [
        path.read_text(encoding="utf-8")
        for path in sorted(FIXTURES.glob("*_[12].html"))
    ]


def test_parse_saved_archive_pages(archive):
    first, second = [parse_page(html, number) for number, html in enumerate(archive, 1)]
    assert (first.first_row, first.last_row, first.total_rows) == (1, 10, 5943)
    assert (second.first_row, second.last_row, second.total_rows) == (11, 20, 5943)
    assert first.has_next and second.has_next
    assert first.rows.iloc[0]["date"] == pd.Timestamp("2026-12-15")
    assert first.rows.iloc[0]["price_avg"] == 2574.50
    assert second.rows.iloc[0]["auctioneer"] == "Spice More Trading Company, Kumily"
    assert second.rows.iloc[0]["qty_sold"] == 49624


@pytest.mark.parametrize(
    ("old", "new"),
    [("Avg.Price (Rs./Kg)", "Average"), ("displaying 1-10", "displaying 1-9")],
)
def test_layout_change_rejected(archive, old, new):
    with pytest.raises(LayoutError):
        parse_page(archive[0].replace(old, new, 1), 1)


def test_dry_run_stops_on_first_page_and_writes_nothing(archive, tmp_path, capsys):
    calls = []

    def get_page(number):
        calls.append(number)
        return archive[number - 1]

    store = tmp_path / "store"
    assert fetch.run(dry_run=True, store_path=store, get_page=get_page) == 3
    assert calls == [1]
    assert "Would add 3 auction rows" in capsys.readouterr().out
    assert not store.exists()


def test_known_date_can_continue_across_pages(archive):
    first = parse_page(archive[0], 1)
    known = {list(row_keys(first.rows))[-1]}
    pages = [archive[0], archive[1].replace("09-Dec-2026", "10-Dec-2026", 1)]
    calls = []

    def get_page(number):
        calls.append(number)
        return pages[number - 1]

    rows = fetch.discover_new(known, get_page, max_pages=3)
    assert calls == [1, 2]
    assert len(rows) == 10
    assert rows.iloc[-1]["auctioneer"] == "Spice More Trading Company, Kumily"


def test_run_is_idempotent_and_pipeline_can_read_new_rows(
    archive, tmp_path, monkeypatch
):
    # An equivalent malformed value exercises repair metadata through Parquet.
    pages = [archive[0].replace("2574.50</td>", "2574..50</td>", 1), archive[1]]
    seed = tmp_path / "seed.datauri.txt"
    original = config.RAW_FILE.read_bytes()
    seed.write_bytes(original)
    store = tmp_path / "store"

    def get_page(number):
        return pages[number - 1]

    assert fetch.run(seed_path=seed, store_path=store, get_page=get_page) == 3
    (batch,) = store.glob("*.parquet")
    before = batch.read_bytes()
    assert before.startswith(b"PAR1") and before.endswith(b"PAR1")
    assert fetch.run(seed_path=seed, store_path=store, get_page=get_page) == 0
    assert list(store.glob("*.parquet")) == [batch]
    assert batch.read_bytes() == before
    assert seed.read_bytes() == original
    assert len(read_store(store)) == 3

    monkeypatch.setattr(config, "RAW_FILE", seed)
    monkeypatch.setattr(config, "RAW_STORE_DIR", store)
    rows, repairs = load_raw_with_repairs(seed)
    assert len(rows) == 5943
    assert len(repairs) == 9
    assert repairs[-1]["original"] == "2574..50"
    assert repairs[-1]["value"] == 2574.50


def test_store_key_keeps_changed_numbers_and_deduplicates_missing_values(
    archive, tmp_path
):
    seed = parse_page(archive[0], 1).rows.iloc[[0]].copy()
    seed["price_min"] = float("nan")
    changed = seed.assign(price_avg=2600.0)
    candidates = pd.concat([seed, changed, changed], ignore_index=True)
    store = tmp_path / "store"
    assert append_batch(store, seed, candidates) == 1
    assert append_batch(store, seed, candidates) == 0
    assert list(row_keys(read_store(store))) == list(row_keys(changed))


@pytest.mark.parametrize("cap", [1, 2])
def test_incomplete_scan_never_writes_partial_rows(archive, tmp_path, cap):
    seed = tmp_path / "older.datauri.txt"
    seed.write_text(
        "<tr>" + "<td>heading</td>" * 8 + "</tr>"
        "<tr><td>2026-01-01</td><td>A</td>" + "<td>1</td>" * 6 + "</tr>",
        encoding="utf-8",
    )
    pages = [archive[0], "<html>unexpected layout</html>"]
    store = tmp_path / "store"
    message = "Page cap" if cap == 1 else "layout changed"
    with pytest.raises(fetch.IngestionError, match=message):
        fetch.run(
            max_pages=cap,
            seed_path=seed,
            store_path=store,
            get_page=lambda number: pages[number - 1],
        )
    assert not store.exists()


@pytest.mark.parametrize(
    ("page", "query", "expected_delays"), [(1, "", [1.5]), (2, "?page=2", [1.5, 1.5])]
)
def test_fetch_retries_transient_errors_and_spaces_requests(
    monkeypatch, page, query, expected_delays
):
    headers = Message()
    response = BytesIO(b"auction page")
    response.headers = headers
    responses = iter(
        [HTTPError("https://example.org", 503, "busy", headers, None), response]
    )
    delays = []
    requests = []

    class FakeOpener:
        def open(self, request, timeout):
            requests.append((request, timeout))
            result = next(responses)
            if isinstance(result, Exception):
                raise result
            return result

    monkeypatch.setattr(fetch, "build_opener", lambda *_: FakeOpener())
    monkeypatch.setattr(fetch.time, "sleep", delays.append)
    assert fetch.fetch_page(page) == "auction page"
    assert delays == expected_delays
    expected_url = (
        "https://www.indianspices.com/marketing/price/domestic/daily-price-small.html"
        + query
    )
    assert [request.full_url for request, _ in requests] == [expected_url] * 2
    assert all(
        request.get_method() == "GET" and not request.has_header("Cookie")
        for request, _ in requests
    )
    assert all(
        request.get_header("User-agent") == fetch.USER_AGENT for request, _ in requests
    )
