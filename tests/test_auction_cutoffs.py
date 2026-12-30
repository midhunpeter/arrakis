"""Information-cutoff regressions starting from auction rows, on a fixed Sunday grid."""

import sys
from contextlib import nullcontext
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from cardamom import config, pipeline
from cardamom.data import clean_auctions, weekly_series
from cardamom.eval.backtest import rolling_backtest
from cardamom.eval.intervals import QUANTILES
from cardamom.eval.metrics import metrics
from cardamom.features import build_features
from cardamom.ingest import parse_export
from cardamom.models.ml import DirectRegression
from tests.helpers import auction_rows

WEEKS = pd.date_range("2018-11-04", periods=198, freq="W-SUN")
GRID = WEEKS[182:195:4]
GAP = WEEKS[185:188]
MODELS = [
    "naive",
    "drift",
    "ridge",
    "gbm",
    "ensemble",
    "seasonal_naive",
    "momentum",
    "ets",
    "arima",
    "theta",
    "chronos",
]


@pytest.fixture(scope="module")
def auctions():
    rows = []
    for i, sunday in enumerate(WEEKS):
        if sunday in GAP:
            continue
        for offset, seller in enumerate(("A", "B")):
            price = 900 + i + 28 * np.sin(i / 3 + offset)
            sold = 50 + (7 * i + 11 * offset) % 25
            rows.append(
                (
                    sunday - pd.Timedelta(days=1 - offset),
                    seller,
                    2,
                    sold + 5,
                    sold,
                    price + 2,
                    price - 2,
                    price,
                )
            )
    return auction_rows(rows)


def rebuild(rows):
    return weekly_series(clean_auctions(rows))


def mutate_after(rows, cutoff, kind):
    altered = rows.copy()
    future = rows.date > cutoff
    if kind == "price":
        altered.loc[future, ["price_min", "price_avg", "price_max"]] *= 3
    elif kind == "quantity":
        altered.loc[future & rows.auctioneer.eq("B"), ["qty_arrived", "qty_sold"]] *= 4
    elif kind == "membership":
        # Remove one future seller and introduce an unmapped entrant.
        altered = altered.loc[~(future & rows.auctioneer.eq("A"))].copy()
        altered.loc[altered.date > cutoff, "auctioneer"] = "New entrant"
    else:
        raise ValueError(kind)
    return altered


@pytest.mark.parametrize("kind", ["price", "quantity", "membership"])
def test_features_match_as_issued_auction_prefixes(auctions, kind):
    for origin in GRID.difference(GAP):
        prefix = rebuild(auctions.loc[auctions.date <= origin])
        altered = rebuild(mutate_after(auctions, origin, kind))
        observed = GRID.intersection(prefix.index[~prefix.imputed])
        assert observed[-1] == origin
        pd.testing.assert_frame_equal(prefix.loc[observed], altered.loc[observed])
        pd.testing.assert_frame_equal(
            build_features(prefix).loc[observed], build_features(altered).loc[observed]
        )


def mock_optional_backends(monkeypatch):
    """Keep the production adapters and replace the external estimators with history spies."""
    histories = {}

    def estimator(name):
        class Estimator:
            def __init__(self, **kwargs):
                pass

            def fit(self, values):
                histories.setdefault(name, []).append(values.copy())
                self.level = values[-3:].mean()
                return self

            def predict(self, h):
                return {"mean": np.full(h, self.level)}

        return Estimator

    monkeypatch.setitem(
        sys.modules,
        "statsforecast.models",
        SimpleNamespace(
            AutoETS=estimator("ets"), ARIMA=estimator("arima"), Theta=estimator("theta")
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "torch",
        SimpleNamespace(
            tensor=np.asarray, float32=np.float32, inference_mode=nullcontext
        ),
    )

    class LocalPipeline:
        def predict_quantiles(self, *, inputs, prediction_length, quantile_levels):
            histories.setdefault("chronos", []).append(inputs.copy())
            offsets = np.asarray(quantile_levels) - 0.5
            values = np.tile(inputs[-3:].mean() + offsets, (1, prediction_length, 1))
            return SimpleNamespace(
                detach=lambda: SimpleNamespace(
                    cpu=lambda: SimpleNamespace(numpy=lambda: values)
                )
            ), None

    from cardamom.models.foundation import Chronos

    monkeypatch.setattr(
        Chronos, "_load", lambda self: setattr(self, "_pipe", LocalPipeline())
    )
    return histories


def evaluate_grid(weekly, models):
    return (
        rolling_backtest(
            weekly, models, start_at=GRID[0], step=4, horizon=4, native_quantiles=True
        )
        .set_index(["origin", "model", "h"])
        .sort_index()
    )


@pytest.mark.parametrize("kind", ["price", "quantity", "membership"])
def test_registered_predictions_match_as_issued(auctions, monkeypatch, kind):
    histories = mock_optional_backends(monkeypatch)
    models = pipeline._evaluation_models(MODELS, legacy=False)
    origins = GRID.difference(GAP)
    full = rebuild(auctions)
    for origin in origins:
        prefix = rebuild(auctions.loc[auctions.date <= origin])
        altered = rebuild(mutate_after(auctions, origin, kind))
        assert not altered.loc[origin + pd.Timedelta(weeks=1) :].equals(
            full.loc[origin + pd.Timedelta(weeks=1) :]
        )
        histories.clear()
        forecasts = evaluate_grid(altered, models)
        assert GAP.intersection(forecasts.index.get_level_values("origin")).empty
        assert not forecasts.target_week.isin(GAP).any()
        at_origin = forecasts.loc[origin]
        # Check both presence and absence of targets on the anchored grid.
        horizons = [
            h
            for h in range(1, 5)
            if origin + pd.Timedelta(weeks=h) not in GAP
            and origin + pd.Timedelta(weeks=h) <= altered.index[-1]
        ]
        assert set(at_origin.index) == {(m, h) for m in MODELS for h in horizons}
        for name, contexts in histories.items():
            call = list(origins).index(origin)
            np.testing.assert_allclose(contexts[call], np.log(prefix.price), rtol=1e-6)
        assert set(histories) == {"ets", "arima", "theta", "chronos"}
        for model in models:
            at_model = at_origin.loc[model.name]
            positions = at_model.index.to_numpy() - 1
            expected = model.predict_path(prefix, 4)
            np.testing.assert_array_equal(at_model.pred_change, expected[positions])
            if model.name == "chronos":
                np.testing.assert_array_equal(
                    at_model[list(QUANTILES)],
                    model.predict_quantile_paths(prefix, 4)[positions],
                )


@pytest.mark.parametrize("kind", ["price", "quantity", "membership"])
def test_split_quantiles_and_cutoff_are_frozen(auctions, monkeypatch, kind):
    # Pin both starts so truncating the fixture never reanchors the origin grid.
    starts = {"since_2020": GRID[0], "recent_3y": GRID[2]}
    monkeypatch.setattr(
        config,
        "BACKTEST_WINDOWS",
        {name: {"start_at": date} for name, date in starts.items()},
    )
    cutoff = GRID[-1]
    models = pipeline._evaluation_models(["naive", "ridge"], legacy=False)

    def evaluate(rows):
        return pipeline._evaluate(
            rebuild(rows), models, step=4, legacy=False, verbose=False
        )

    before, scores, calibration = evaluate(auctions.loc[auctions.date <= cutoff])
    after, changed_scores, changed_calibration = evaluate(
        mutate_after(auctions, cutoff, kind)
    )
    reference, _, _ = evaluate(auctions)
    keys = ["origin", "target_week", "model", "h"]
    for name, score, changed in zip(starts, scores, changed_scores, strict=True):
        pd.testing.assert_frame_equal(calibration[name], changed_calibration[name])
        through = calibration[name].target_week.max()
        assert through < starts[name]
        assert score.calibration_through.eq(through).all()
        assert changed.calibration_through.eq(through).all()
        cols = ["pred_change", *QUANTILES]
        old = before[name].set_index(keys)[cols].sort_index()
        common = after[name].loc[after[name].target_week <= cutoff].set_index(keys)
        assert not old.empty and old.notna().all().all()
        pd.testing.assert_frame_equal(old, common[cols].sort_index())
        # Also compare forecasts whose outcomes changed beyond the cutoff.

        def issued(frame):
            return frame.loc[frame.origin <= cutoff].set_index(keys)[cols].sort_index()

        pd.testing.assert_frame_equal(issued(reference[name]), issued(after[name]))


def test_direct_fit_only_sees_mature_observed_labels(auctions):
    origin = GRID[-1]
    weekly = rebuild(auctions)
    history = weekly.loc[:origin]
    seen = []

    class FitSpy:
        def fit(self, features, labels):
            h = len(seen) + 1
            target = features.index + pd.Timedelta(weeks=h)
            assert target.max() <= origin
            assert not weekly.loc[target, "imputed"].any()
            assert not weekly.loc[features.index, "imputed"].any()
            np.testing.assert_array_equal(
                labels,
                np.log(weekly.loc[target, "price"].to_numpy())
                - np.log(weekly.loc[features.index, "price"].to_numpy()),
            )
            seen.append(h)

        def predict(self, features):
            assert features.index.tolist() == [origin]
            return [0.0]

    DirectRegression("spy", FitSpy).predict_path(history, 12)
    assert seen == list(range(1, 13))


def test_future_read_is_detected_by_cutoff_comparison(auctions):
    origin = GRID[0]

    def leaked_prediction(rows):
        weekly = rebuild(rows)

        class LeakyModel:
            name = "leaky"

            def predict_path(self, history, horizon):
                # Deliberate access outside the supplied history.
                future = history.index[-1] + pd.Timedelta(weeks=1)
                return np.repeat(
                    np.log(weekly.at[future, "price"] / history.price.iloc[-1]), horizon
                )

        return evaluate_grid(weekly, [LeakyModel()]).loc[
            (origin, "leaky", 1), "pred_change"
        ]

    reference = leaked_prediction(auctions)
    changed = leaked_prediction(mutate_after(auctions, origin, "price"))
    assert changed - reference == pytest.approx(np.log(3))
    with pytest.raises(AssertionError):
        np.testing.assert_array_equal(reference, changed)


@pytest.fixture(scope="module")
def seed_auctions():
    raw, _ = parse_export(config.RAW_FILE)
    return raw


@pytest.mark.parametrize(
    ("first", "last"), [("2020-03-29", "2020-05-24"), ("2021-05-16", "2021-06-20")]
)
def test_seed_gap_features_at_common_observed_origins(seed_auctions, first, last):
    full = rebuild(seed_auctions)
    gap = pd.date_range(first, last, freq="W-SUN")
    assert full.loc[gap, "imputed"].all()
    grid = pd.date_range("2020-01-05", "2021-12-31", freq="4W-SUN")
    # When Sunday has no auctions, the first following auction date confirms
    # the week has closed. Keep only prefixes ending at the selected origin.
    sides = [grid[grid < gap[0]][-3:], grid[grid > gap[-1]][:3]]
    for candidates in sides:
        compared = []
        for date in candidates:
            confirmed = seed_auctions.loc[seed_auctions.date >= date, "date"].min()
            prefix = rebuild(seed_auctions.loc[seed_auctions.date <= confirmed])
            if prefix.index[-1] == date and not prefix.at[date, "imputed"]:
                pd.testing.assert_series_equal(
                    build_features(prefix).loc[date], build_features(full).loc[date]
                )
                compared.append(date)
        assert compared, "Expected a common observed origin on each side of the gap"


@pytest.mark.parametrize("sunday", ["2021-09-26", "2022-02-27"])
def test_unclosed_saturday_cannot_be_issued(seed_auctions, sunday):
    sunday = pd.Timestamp(sunday)
    rows = seed_auctions
    assert (
        rows.date.eq(sunday).any() and rows.date.eq(sunday - pd.Timedelta(days=1)).any()
    )
    saturday = rebuild(rows.loc[rows.date < sunday])
    closed = rebuild(rows.loc[rows.date <= sunday])
    next_auction = rows.loc[rows.date > sunday, "date"].min()
    pd.testing.assert_frame_equal(closed, rebuild(rows.loc[rows.date <= next_auction]))
    assert closed.index[-1] == sunday
    assert saturday.index[-1] < sunday, (
        "Saturday snapshot includes the unfinished Sunday week"
    )


def test_scorer_rejects_imputed_origin_in_supplied_forecasts(auctions):
    weekly = rebuild(auctions)
    bt = evaluate_grid(
        weekly, pipeline._evaluation_models(["naive"], False)
    ).reset_index()
    good = bt.loc[bt.h.eq(1)]
    injected = good.iloc[[0]].assign(
        origin=GAP[-1], target_week=GAP[-1] + pd.Timedelta(weeks=1)
    )
    scored = metrics(pd.concat([good, injected]), weekly=weekly)
    assert scored.n.item() == len(good), "Standalone scoring included an imputed origin"
