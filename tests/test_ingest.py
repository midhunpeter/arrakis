import base64
import math

import numpy as np

from cardamom import config
from cardamom.ingest import parse_export, repair_number


def test_repair_number_cases():
    assert repair_number("64,999.9") == (64999.9, False)  # thousands separator: normal
    assert repair_number("1,148 .00") == (1148.0, True)  # inner whitespace
    assert repair_number("4111\t.00") == (4111.0, True)
    assert repair_number("3666..00") == (3666.0, True)  # doubled dot
    assert repair_number("589.00..") == (589.0, True)  # trailing dots
    assert repair_number("3169.59.00") == (3169.59, True)  # two decimal parts
    v, flagged = repair_number("abc")
    assert math.isnan(v) and flagged


def test_blank_is_nan_not_repair():
    v, flagged = repair_number("")
    assert np.isnan(v) and flagged is False


def _payload(rows):
    head = (
        "<tr>"
        + "".join(
            f"<td><strong>{h}</strong></td>"
            for h in [
                "Date of Auction",
                "Auctioneer",
                "No.of Lots",
                "Total Qty Arrived (Kgs)",
                "Qty Sold (Kgs)",
                "MaxPrice (Rs./Kg)",
                "MinPrice (Rs./Kg)",
                "Avg.Price (Rs./Kg)",
            ]
        )
        + "</tr>"
    )
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    html = f"<html><body><table>{head}{body}</table></body></html>"
    return (
        "data:application/vnd.ms-excel;base64,"
        + base64.b64encode(html.encode()).decode()
    )


def test_parse_synthetic_payload():
    p = _payload(
        [
            [
                "2026-01-02",
                "A &amp; Co",
                "10",
                "1,000.5",
                "900",
                "3,000",
                "2,500",
                "2,750.25",
            ],
            ["2026-01-01", "B", "5", "500", "500", "3000..00", "", "2900"],
        ]
    )
    df, repairs = parse_export(p)
    assert len(df) == 2 and df.loc[0, "auctioneer"] == "A & Co"
    assert df.loc[0, "qty_arrived"] == 1000.5 and df.loc[1, "price_max"] == 3000.0
    assert np.isnan(df.loc[1, "price_min"])
    assert [r["field"] for r in repairs] == ["price_max"]


def test_real_export_shape_and_repairs(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    df, repairs = parse_export(config.RAW_FILE)
    assert len(df) == 5940
    assert df["date"].min().strftime("%Y-%m-%d") == "2014-11-07"
    assert len(repairs) == 8
    assert df[["qty_sold", "price_avg"]].notna().all().all()
