import numpy as np
import pandas as pd
import pytest

from cardamom.analytics.seasonality import seasonality
from cardamom.analytics.supply import supply_analysis
from cardamom.analytics.volatility import (
    largest_weekly_moves,
    price_episodes,
    rolling_volatility,
)
from tests.helpers import synthetic_weekly


def test_seasonality_uses_iso_weeks_and_calendar_months_excluding_imputations():
    weekly = synthetic_weekly(4, imputed_at=(2,), start="2018-12-23")
    weekly["price"] = [100.0, 120.0, 1_000.0, 140.0]

    report = seasonality(weekly)

    assert report.year_overlay["year"].tolist() == [2018, 2018, 2019, 2019]
    assert report.year_overlay["week"].tolist() == [51, 52, 1, 2]
    assert pd.isna(report.year_overlay["price"].iloc[2])
    assert report.monthly_price_by_year.loc[2018, 12] == 110
    assert report.monthly_price_by_year.loc[2019, 1] == 140
    assert report.monthly_deviation_pct.isna().all()
    assert report.annual_spread_pct is None
    assert not report.weak_relative_to_annual


def test_seasonal_spread_is_computed_and_annual_spread_uses_complete_years():
    index = pd.date_range("2018-01-07", "2023-06-25", freq="W-SUN")
    weekly = pd.DataFrame(
        {
            "price": np.select(
                [index.year < 2020, index.year < 2023], [100.0, 220.0], default=900.0
            ),
            "imputed": False,
        },
        index=index,
    )
    july_gap = pd.Timestamp("2021-07-04")
    weekly.loc[july_gap, ["price", "imputed"]] = [10000.0, True]

    report = seasonality(weekly)

    assert report.monthly_price_by_year.loc[2021, 7] == 220
    assert report.monthly_deviation_pct.notna().all()
    assert report.seasonal_spread_pct == pytest.approx(
        report.monthly_deviation_pct.std(ddof=0)
    )
    annual = np.array([100, 100, 220, 220, 220])
    assert report.annual_spread_pct == pytest.approx(100 * annual.std() / annual.mean())
    assert not report.weak_relative_to_annual
    weekly.loc[weekly.index.year == 2023, "price"] = 220
    assert seasonality(weekly).weak_relative_to_annual


def test_seasonal_deviation_uses_the_trailing_observed_values():
    weekly = synthetic_weekly(53, imputed_at=(1,), start="2020-01-05")
    weekly["price"] = 100.0
    weekly.iloc[1, weekly.columns.get_loc("price")] = 9999.0
    weekly.iloc[-2, weekly.columns.get_loc("price")] = 200.0

    report = seasonality(weekly)

    baseline = (50 * 100 + 200) / 51
    assert report.monthly_deviation_pct.loc[12] == pytest.approx(
        (200 / baseline - 1) * 100
    )
    assert report.monthly_deviation_pct.loc[1] == pytest.approx(
        (100 / baseline - 1) * 100
    )
    assert not report.weak_relative_to_annual


def test_weekly_volatility_and_large_moves_exclude_both_sides_of_imputed_weeks():
    weekly = synthetic_weekly(36, imputed_at=(16,))
    returns = np.linspace(-0.025, 0.04, len(weekly) - 1)
    weekly["price"] = 100 * np.exp(np.r_[0, returns.cumsum()])
    weekly.loc[weekly.index[16], "price"] *= 10

    vol = rolling_volatility(weekly)
    moves = largest_weekly_moves(weekly)

    assert vol.iloc[:13].isna().all()
    assert vol.iloc[13] == pytest.approx(returns[:13].std(ddof=1) * 100)
    assert vol.iloc[16:30].isna().all()
    assert vol.iloc[30] == pytest.approx(returns[17:30].std(ddof=1) * 100)
    assert len(moves) == 10
    assert moves["change_pct"].abs().is_monotonic_decreasing
    assert not moves.index.isin(weekly.index[[16, 17]]).any()
    assert moves.iloc[0]["change_pct"] == pytest.approx(np.expm1(returns[-1]) * 100)


def test_price_episodes_use_observed_extremes_and_confirm_at_the_reversal():
    weekly = synthetic_weekly(10, imputed_at=(3,))
    weekly["price"] = [
        100.0,
        120.0,
        150.0,
        1000.0,
        110.0,
        100.0,
        105.0,
        126.0,
        140.0,
        135.0,
    ]

    episodes = price_episodes(weekly)

    assert episodes["direction"].tolist() == ["Rally", "Drawdown", "Rally"]
    assert episodes["start"].tolist() == list(weekly.index[[0, 2, 5]])
    assert episodes["end"].tolist() == list(weekly.index[[2, 5, 8]])
    assert episodes["change_pct"].tolist() == pytest.approx([50, -100 / 3, 40])
    assert episodes["status"].tolist() == ["Confirmed", "Confirmed", "Ongoing"]


def test_price_episodes_include_exact_threshold_and_ignore_smaller_swings():
    weekly = synthetic_weekly(3)
    weekly["price"] = [100.0, 75.0, 93.75]
    assert price_episodes(weekly)["change_pct"].tolist() == pytest.approx([-25, 25])
    weekly["price"] = [100.0, 76.0, 94.0]
    assert price_episodes(weekly).empty


def test_supply_pairs_exclude_gap_windows_and_zero_arrivals():
    weekly = synthetic_weekly(32, imputed_at=(12,))
    weekly["qty_arrived"] = 100.0
    weekly["qty_sold"] = 110.0
    weekly.loc[weekly.index[4], "qty_arrived"] = 0

    report = supply_analysis(weekly)

    assert report.weekly_supply["sell_through_pct"].iloc[0] == pytest.approx(110)
    assert report.weekly_supply.iloc[12].isna().all()
    unavailable = weekly.index[[4, *range(8, 13), *range(28, 32)]]
    assert not report.forward_pairs.index.isin(unavailable).any()
    assert report.forward_pairs.index.equals(weekly.index.difference(unavailable))
    assert report.forward_pairs["forward_change_pct"].iloc[0] == pytest.approx(
        (weekly["price"].iloc[4] / weekly["price"].iloc[0] - 1) * 100
    )


def test_supply_correlation_is_dated_at_realization_and_uses_a_trailing_window():
    weekly = synthetic_weekly(85, seed=16)
    weekly["qty_arrived"] = 100.0

    report = supply_analysis(weekly)
    observed = report.rolling_correlation

    assert observed.iloc[:29].isna().all()
    first_pairs = report.forward_pairs.iloc[:26]
    assert observed.iloc[29] == pytest.approx(
        first_pairs["sell_through_pct"].corr(first_pairs["forward_change_pct"])
    )
    last_pairs = report.forward_pairs.iloc[-52:]
    assert observed.iloc[-1] == pytest.approx(
        last_pairs["sell_through_pct"].corr(last_pairs["forward_change_pct"])
    )
    weekly.loc[weekly.index[32], "imputed"] = True
    with_gap = supply_analysis(weekly)
    assert pd.isna(with_gap.rolling_correlation.iloc[32])
    first_realized_window = with_gap.forward_pairs.loc[: weekly.index[50 - 4]]
    assert with_gap.rolling_correlation.iloc[50] == pytest.approx(
        first_realized_window["sell_through_pct"].corr(
            first_realized_window["forward_change_pct"]
        )
    )
