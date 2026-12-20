import csv

from cardamom import config
from cardamom.data import clean_auctions, weekly_series
from cardamom.data.quality import build_quality_report
from cardamom.pipeline import run
from tests.helpers import auction_rows


def test_quality_report_with_unknown_auctioneer_and_separate_gaps():
    first = ("2026-01-05", "RNS SPICES", 1, 100, 110, 1200, 0, 1000)
    raw = auction_rows(
        [
            first,
            first,
            ("2026-01-26", " New Auctioneer ", 1, 100, 90, 1300, None, 1100),
            ("2026-02-09", "New Auctioneer", 1, 100, 90, 1400, 1000, 1200),
            ("2026-02-15", "RNS SPICES", 1, 100, 90, 1400, 1000, 1200),
            ("2026-02-16", "RNS SPICES", 1, 100, 90, 1400, 1000, 1200),
        ]
    )
    clean = clean_auctions(raw)
    weekly = weekly_series(clean, start="2026-01-05")
    repairs = [{"row": 2, "field": "price_avg"}, {"row": 2, "field": "price_max"}]
    report = build_quality_report(raw, clean, weekly, repairs)

    assert report["summary"] == {
        "raw_rows": 6,
        "clean_rows": 5,
        "duplicates_removed": 1,
        "price_min_zero_rows": 2,
        "price_min_missing_rows": 1,
        "qty_sold_over_arrived_rows": 2,
        "repaired_rows": 1,
        "imputed_weeks": 3,
        "last_complete_week": "2026-02-15",
    }
    assert report["repairs"] == repairs
    assert report["imputed_ranges"] == [
        {"first_date": "2026-01-18", "last_date": "2026-01-25", "weeks": 2},
        {"first_date": "2026-02-08", "last_date": "2026-02-08", "weeks": 1},
    ]
    assert report["auctioneers"] == [
        {
            "auctioneer_raw": "New Auctioneer",
            "auctioneer": "New Auctioneer",
            "first_date": "2026-01-26",
            "last_date": "2026-02-09",
            "row_count": 2,
            "status": "unmapped",
        },
        {
            "auctioneer_raw": "RNS SPICES",
            "auctioneer": "RNS Spices",
            "first_date": "2026-01-05",
            "last_date": "2026-02-16",
            "row_count": 3,
            "status": "mapped",
        },
    ]


def test_pipeline_writes_quality_csv_with_source_repairs(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(config, "ARTIFACT_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    run(model_names=["naive"], step=8, verbose=False, run_id="quality-check")

    path = config.RESULTS_DIR / "runs/quality-check/snapshot/data_quality.csv"
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    summary = {
        row["metric"]: row["value"] for row in rows if row["section"] == "summary"
    }
    assert summary["duplicates_removed"] == "6"
    assert summary["price_min_zero_rows"] == "288"
    assert summary["price_min_missing_rows"] == "36"
    assert summary["imputed_weeks"] == "15"
    assert summary["last_complete_week"] == "2026-12-13"
    repairs = [row for row in rows if row["section"] == "repairs"]
    assert len(repairs) == 8
    assert summary["repaired_rows"] == "8"
    assert all(row["row"] and row["field"] and row["original"] for row in repairs)
    assert len([row for row in rows if row["section"] == "auctioneers"]) == 21
