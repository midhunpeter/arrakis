import numpy as np
import pandas as pd
import pytest

from cardamom.analytics.chart import price_figure
from cardamom.analytics.market import market_overview, weekly_price_history
from tests.helpers import synthetic_weekly


def test_market_overview_uses_weekly_prices_and_sums_only_the_latest_complete_week():
    weekly = synthetic_weekly(60)
    weekly["price"] = np.arange(100, 160, dtype=float)
    weekly.loc[weekly.index[-10], "price"] = 180
    weekly.loc[weekly.index[-20], "price"] = 80
    last = weekly.index[-1]
    daily = pd.DataFrame(
        {"qty_sold": [900, 100, 80, 1000]},
        index=last + pd.to_timedelta([-7, -6, 0, 1], unit="D"),
    )

    result = market_overview(weekly, daily)

    assert result.price == 159
    assert result.changes == pytest.approx(
        {weeks: (159 / (159 - weeks) - 1) * 100 for weeks in (1, 4, 13, 52)}
    )
    assert result.distance_from_high == pytest.approx((159 / 180 - 1) * 100)
    assert result.distance_from_low == pytest.approx((159 / 80 - 1) * 100)
    assert result.history_percentile == pytest.approx(59 / 60 * 100)
    assert result.sold_kg == 180


def test_short_history_and_percentile_ties():
    weekly = synthetic_weekly(3)
    weekly["price"] = [100.0, 140.0, 100.0]
    daily = pd.DataFrame({"qty_sold": []}, index=pd.DatetimeIndex([]))

    result = market_overview(weekly, daily)

    assert result.changes[1] == pytest.approx((100 / 140 - 1) * 100)
    assert [result.changes[weeks] for weeks in (4, 13, 52)] == [None] * 3
    assert result.distance_from_high is None and result.distance_from_low is None
    assert result.history_percentile == pytest.approx(2 / 3 * 100)
    assert result.sold_kg is None


def test_moving_averages_are_trailing_and_leave_the_source_untouched():
    weekly = synthetic_weekly(30)
    original = weekly.copy()
    history = weekly_price_history(weekly)

    for weeks in (8, 26):
        smooth = history[f"average_{weeks}w"]
        assert smooth.iloc[: weeks - 1].isna().all()
        assert smooth.iloc[weeks - 1] == pytest.approx(
            weekly["price"].iloc[:weeks].mean()
        )
        assert smooth.iloc[-1] == pytest.approx(weekly["price"].iloc[-weeks:].mean())
    pd.testing.assert_frame_equal(weekly, original)


def test_price_chart_filters_dates_without_restarting_averages():
    weekly = synthetic_weekly(40, imputed_at=(30, 31, 34))
    weekly.loc[weekly.index[29], "price_min"] = np.nan
    start, end = weekly.index[[28, 36]]

    figure = price_figure(weekly, (start.date(), end.date()), logarithmic=True)
    lower_band, upper_band, observed, imputed, average_8w, average_26w = figure.data

    assert figure.layout.yaxis.type == "log"
    assert observed.x[0] == start and observed.x[-1] == end
    assert np.isnan(observed.y[2]) and np.isnan(observed.y[3])
    assert imputed.name == "Imputed weeks" and imputed.line.dash == "dot"
    assert list(imputed.x) == [*weekly.index[29:33], None, *weekly.index[33:36], None]
    assert upper_band.fill == "tonexty"
    assert np.isnan(lower_band.y[1]) and np.isnan(upper_band.y[1])
    assert average_8w.y[0] == pytest.approx(weekly["price"].iloc[21:29].mean())
    assert average_26w.y[0] == pytest.approx(weekly["price"].iloc[3:29].mean())
