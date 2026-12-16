import pandas as pd
import pytest

from cardamom.analytics.auctioneers import (
    auctioneer_activity,
    auctioneer_premiums,
    auctioneer_volume_shares,
)


def _auctions(rows):
    return pd.DataFrame(
        rows,
        columns=[
            "date",
            "auctioneer_raw",
            "auctioneer",
            "price_avg",
            "weight",
            "valid",
        ],
    ).assign(date=lambda frame: pd.to_datetime(frame["date"]))


def test_auctioneer_premiums_use_weighted_same_day_prices_and_three_distinct_sellers():
    auctions = _auctions(
        [
            ("2025-01-01", "Alpha Ltd", "Alpha", 100, 1, True),
            ("2025-01-01", "Alpha Ltd", "Alpha", 200, 1, True),
            ("2025-01-01", "Beta Ltd", "Beta", 200, 2, True),
            ("2025-01-01", "Gamma Ltd", "Gamma", 100, 2, True),
            ("2025-01-02", "Alpha Ltd", "Alpha", 180, 1, True),
            ("2025-01-02", "Beta Ltd", "Beta", 120, 1, True),
            ("2025-01-02", "Gamma Ltd", "Gamma", 150, 1, True),
            ("2025-01-03", "Alpha Ltd", "Alpha", 500, 1, True),
            ("2025-01-03", "Alpha Ltd", "Alpha", 500, 1, True),
            ("2025-01-03", "Beta Ltd", "Beta", 10, 1, True),
            ("2025-01-03", "Delta Ltd", "Delta", 3000, 0, False),
        ]
    )

    premiums = auctioneer_premiums(auctions).set_index("auctioneer")

    # Both eligible daily markets average 150. Alpha averages 150 and 180.
    assert premiums.loc[
        ["Alpha", "Beta", "Gamma"], "premium_pct"
    ].tolist() == pytest.approx([10, (100 / 3 - 20) / 2, -50 / 3])
    assert premiums["eligible_days"].to_dict() == {
        "Alpha": 2,
        "Beta": 2,
        "Gamma": 2,
        "Delta": 0,
    }
    assert pd.isna(premiums.loc["Delta", "premium_pct"])


def test_volume_shares_include_zero_for_inactive_years_and_record_activity():
    auctions = _auctions(
        [
            ("2024-12-30", "Alpha Ltd", "Alpha", 100, 1, True),
            ("2024-12-31", "Beta Ltd", "Beta", 200, 3, True),
            ("2025-01-01", "Alpha Ltd", "Alpha", 110, 2, True),
            ("2025-01-02", "Beta Ltd", "Beta", 300, 0, False),
        ]
    )

    shares = auctioneer_volume_shares(auctions).pivot(
        index="year", columns="auctioneer", values="share_pct"
    )
    activity = auctioneer_activity(auctions).set_index("auctioneer")

    assert shares.loc[2024].to_dict() == {"Alpha": 25, "Beta": 75}
    assert shares.loc[2025].to_dict() == {"Alpha": 100, "Beta": 0}
    assert activity.loc["Beta", "first_date"] == pd.Timestamp("2024-12-31")
    assert activity.loc["Beta", "last_date"] == pd.Timestamp("2025-01-02")
