import numpy as np
import pandas as pd

from cardamom.data import clean_auctions, daily_series, weekly_series
from tests.helpers import auction_rows

COLS = [
    "date",
    "auctioneer",
    "lots",
    "qty_arrived",
    "qty_sold",
    "price_max",
    "price_min",
    "price_avg",
]


def test_clean_rules():
    raw = auction_rows(
        [
            ("2026-01-05", "RNS SPICES", 10, 1000, 900, 3000, 0, 2500),  # min 0 -> NaN
            (
                "2026-01-05",
                "RNS SPICES",
                10,
                1000,
                900,
                3000,
                0,
                2500,
            ),  # exact duplicate -> dropped
            (
                "2026-01-06",
                "KOKO SPICES PRIVATE LIMITED",
                5,
                100,
                500,
                3000,
                2000,
                2600,
            ),  # sold > arrived -> capped
            (
                "2026-01-07",
                "RNS SPICES",
                5,
                100,
                0,
                3000,
                0,
                2500,
            ),  # nothing sold -> invalid
        ]
    )
    c = clean_auctions(raw)
    assert len(c) == 3
    assert (
        c["price_min"].isna().sum() == 2
        and (c.loc[c["price_min"].notna(), "price_min"] == 2000).all()
    )
    capped = c[c["auctioneer"] == "Koko Spices"].iloc[0]
    assert capped["weight"] == 100 and capped["qty_inconsistent"]
    assert c["valid"].tolist().count(False) == 1
    assert c.loc[~c["valid"], "weight"].eq(0).all()


def test_cleaning_preserves_weight_fallback_and_coerces_numeric_values():
    raw = auction_rows(
        [
            ("2026-01-05", " RNS SPICES ", 1, None, "200", 3000, -1, "2100"),
            ("2026-01-05", "New Auctioneer", 1, 0, "100", 2900, 1200, "1500"),
            ("2026-01-05", "Inactive Auctioneer", 1, 20, "10", 0, 0, "bad"),
        ]
    )
    clean = clean_auctions(raw).set_index("auctioneer")
    assert clean.loc["RNS Spices", "auctioneer_raw"] == "RNS SPICES"
    assert clean.loc["RNS Spices", "weight"] == 200
    assert pd.isna(clean.loc["RNS Spices", "price_min"])
    assert clean.loc["New Auctioneer", "weight"] == 100
    assert clean.loc["New Auctioneer", "qty_inconsistent"]
    assert not clean.loc["Inactive Auctioneer", "valid"]
    assert clean.loc["Inactive Auctioneer", "weight"] == 0
    daily = daily_series(clean).iloc[0]
    assert daily["price"] == (200 * 2100 + 100 * 1500) / 300
    assert daily["qty_sold"] == 300 and daily["n_auctions"] == 2


def _week(rows):
    return weekly_series(clean_auctions(auction_rows(rows)), start="2026-01-05")


def test_weekly_is_volume_weighted_and_flags_gaps():
    rows = []
    # Weeks ending 11 Jan, 18 Jan (gap), 25 Jan, and 1 Feb.
    rows += [
        ("2026-01-05", "A", 1, 100, 100, 0, 1, 1000),
        ("2026-01-07", "B", 1, 300, 300, 0, 1, 2000),
    ]
    rows += [("2026-01-19", "A", 1, 100, 100, 0, 1, 3000)]
    rows += [("2026-01-26", "A", 1, 100, 100, 0, 1, 3000)]
    rows += [("2026-02-01", "A", 1, 100, 100, 0, 1, 3000)]
    w = _week(rows)
    assert np.isclose(
        w["price"].iloc[0], (1000 * 100 + 2000 * 300) / 400
    )  # volume-weighted
    assert w["imputed"].tolist() == [False, True, False, False]
    p0, pgap, p2 = w["price"].iloc[0], w["price"].iloc[1], w["price"].iloc[2]
    assert np.isclose(pgap, np.sqrt(p0 * p2))  # log-linear interpolation
    assert w.index.freqstr in (None, "W-SUN") and (w.index.day_of_week == 6).all()


def test_partial_last_week_dropped():
    rows = [
        ("2026-01-05", "A", 1, 100, 100, 0, 1, 1000),
        ("2026-01-12", "A", 1, 100, 100, 0, 1, 1100),
        ("2026-01-19", "A", 1, 100, 100, 0, 1, 1200),
    ]  # Monday; week ends Sun 25 Jan -> unfinished
    w = _week(rows)
    assert w.index[-1] == pd.Timestamp("2026-01-18")


def test_invalid_sale_date_can_confirm_week_completion():
    weekly = _week(
        [
            ("2026-01-10", "A", 1, 100, 100, 0, 1, 1000),
            ("2026-01-11", "A", 1, 100, 0, 0, 1, 3000),
        ]
    )
    assert weekly.index.tolist() == [pd.Timestamp("2026-01-11")]
    assert weekly["n_auctions"].tolist() == [1]
    assert np.isclose(weekly["price"].iloc[0], 1000)
