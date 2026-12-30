import hashlib
import json
from datetime import datetime

import pandas as pd
import pytest

from cardamom.analytics.alerts import market_alerts
from cardamom.analytics.volatility import rolling_volatility
from cardamom.digest import preview
from tests.helpers import synthetic_weekly

CUTOFF = pd.Timestamp("2026-12-13")
NOW = datetime.fromisoformat("2026-12-15T11:00:00+05:30")


def history(prices):
    weekly = synthetic_weekly(len(prices))
    weekly.index = pd.date_range(
        end=CUTOFF, periods=len(prices), freq="W-SUN", name="week_end"
    )
    return weekly.assign(price=prices, qty_arrived=1200, qty_sold=1000)


def triggered(weekly):
    return set(market_alerts(weekly, CUTOFF))


@pytest.mark.parametrize(
    ("current", "fires"),
    [(109, True), (91, True), (108, False), (92, False), (105, False)],
)
def test_weekly_move_is_bidirectional_and_strict(current, fires):
    assert ("weekly_move" in triggered(history([100, current]))) == fires


def test_price_crossing_is_upward_and_uses_one_prior_threshold():
    past = [90] * 45 + [95] + [110] * 5 + [90]
    weekly = history([*past, 95])
    assert weekly.price.iloc[:-1].quantile(0.9) < 95
    assert weekly.price.quantile(0.9) == 95
    assert triggered(weekly) == {"price_crossing"}

    assert not triggered(history([100] * 52 + [100]))
    assert not triggered(history([100] * 51 + [106, 105]))
    assert not triggered(history([100] * 51 + [105, 99]))
    assert not triggered(history([100] * 51 + [105]))
    assert triggered(history([100] * 52 + [105])) == {"price_crossing"}


def test_volatility_requires_52_prior_13_week_estimates_and_strict_exceedance():
    assert not triggered(history([100] * 66))
    short = history([100] * 64 + [105])
    assert rolling_volatility(short).iloc[:-1].count() == 51
    assert triggered(short) == {"price_crossing"}
    enough = history([100] * 65 + [105])
    assert rolling_volatility(enough).iloc[:-1].count() == 52
    assert triggered(enough) == {"price_crossing", "high_volatility"}


def test_gaps_never_create_changes_crossings_or_volatility():
    weekly = history([100] * 110 + [130])
    last_week = CUTOFF - pd.Timedelta(weeks=1)
    assert not triggered(weekly.drop(last_week))
    weekly.loc[last_week, "imputed"] = True
    assert not triggered(weekly)
    weekly.loc[last_week, "imputed"] = False
    weekly.loc[CUTOFF - pd.Timedelta(weeks=4), ["imputed", "price"]] = [True, 1e6]
    assert triggered(weekly) == {"weekly_move", "price_crossing"}
    weekly.loc[CUTOFF, "imputed"] = True
    assert not triggered(weekly)

    short = history([100] * 52 + [105])
    short.iloc[0, short.columns.get_loc("imputed")] = True
    assert not triggered(short)


def test_alerts_are_unchanged_by_future_prices_and_imputation():
    weekly = history([100] * 70 + [120])
    expected = market_alerts(weekly, CUTOFF)
    assert set(expected) == {"weekly_move", "price_crossing", "high_volatility"}
    future = weekly.tail(2).set_axis(
        pd.date_range(CUTOFF + pd.Timedelta(weeks=1), periods=2, freq="W-SUN")
    )
    future = future.assign(price=[1, 100_000], imputed=[True, False])
    assert market_alerts(pd.concat([weekly, future]), CUTOFF) == expected


@pytest.fixture
def edition(tmp_path, monkeypatch):
    root = tmp_path / "artifacts"
    monkeypatch.setenv("CARDAMOM_SNAPSHOT_DIR", str(root))
    weekly = history([100] * 70 + [120])
    bundle = {
        "run_id": "frozen",
        "status": "complete",
        "manifest_version": 1,
        "data_through": str(CUTOFF.date()),
        "generated_at": "2026-12-14T02:00:00+05:30",
        "models": ["naive", "ets"],
        "horizon_weeks": 12,
        "forecast_version": 2,
        "nominal_coverage": 0.8,
        "forecast": [],
        "comparison": [],
    }
    for h in range(1, 13):
        for model in bundle["models"]:
            bundle["forecast"].append(
                {
                    "model": model,
                    "h": h,
                    "week_end": (CUTOFF + pd.Timedelta(weeks=h)).isoformat(),
                    "price_point": 120 if model == "naive" else 130,
                    "price_q50": 125,
                    "price_lo": 110,
                    "price_hi": 145,
                    "p_up": 0.5,
                    "p_up_lo": 0.4,
                    "p_up_hi": 0.6,
                    "calibration_n": 10,
                }
            )
            row = {"model": model, "h": h, "status": "FAIL"}
            for window in ("recent_3y", "since_2020"):
                for field, value in {
                    "skill_vs_naive": 0 if model == "naive" else 0.01,
                    "dm_pvalue": 0.1,
                    "coverage_80": 0.90 if model == "naive" else 0.80,
                    "calibration_n": 10,
                    "scored_n": 12,
                    "interval_n": 12,
                }.items():
                    row[f"{field}_{window}"] = value
            bundle["comparison"].append(row)

    def save(run_id="frozen"):
        directory = root / "snapshots" / run_id
        directory.mkdir(parents=True, exist_ok=True)
        weekly.to_csv(directory / "weekly.csv")
        (directory / "forecast_page.json").write_text(json.dumps(bundle))
        for name in ("forecast.csv", "metrics.csv", "backtest.csv"):
            (directory / name).write_text("fixture\n")
        names = (
            "weekly.csv",
            "forecast_page.json",
            "forecast.csv",
            "metrics.csv",
            "backtest.csv",
        )
        hashes = {
            name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
            for name in names
        }
        meta = {k: v for k, v in bundle.items() if k not in {"forecast", "comparison"}}
        raw = json.dumps({**meta, "run_id": run_id, "files": hashes}).encode()
        (directory / "meta.json").write_bytes(raw)
        (root / "current.json").write_text(
            json.dumps(
                {"run_id": run_id, "meta_sha256": hashlib.sha256(raw).hexdigest()}
            )
        )
        return directory

    save()
    return weekly, bundle, save


def test_naive_digest_and_retry_deduplication(edition, tmp_path):
    _, bundle, save = edition
    state = tmp_path / "private"
    state.mkdir()
    ledger = state / "ledger.sqlite3"
    ledger.write_bytes(b"delivery ledger sentinel")
    digest, alerts = preview(state, now=NOW)
    assert "**Cutoff** 2026-12-13 · **Run** `frozen`" in digest
    assert "**Observed price** ₹120.00/kg" in digest
    assert (
        "**Price changes** 1w +20.00%, 4w +20.00%, 13w +20.00%, 52w +20.00%" in digest
    )
    assert "**Supply** 1,200 kg arrived, 1,000 kg sold" in digest
    assert "**Horizon** 4w ending 2027-01-10" in digest
    assert "**Selected forecast** naive · ₹120.00/kg" in digest
    assert "`no demonstrated edge`" in digest
    assert "₹110.00–₹145.00/kg (nominal 80%)" in digest
    assert "recent_3y 90.0% (12 forecasts with bands)" in digest
    assert "outside 75–85% for recent_3y, since_2020" in digest
    assert len(alerts) == 3
    assert preview(state, now=NOW) == (digest, ())
    bundle["run_id"] = "revision"
    save("revision")
    assert preview(state, now=NOW)[1] == ()
    assert ledger.read_bytes() == b"delivery ledger sentinel"


def test_passing_horizon_uses_dashboard_choice_only_at_that_horizon(edition, tmp_path):
    _, bundle, save = edition
    for row in bundle["comparison"]:
        if row["model"] == "ets" and row["h"] == 8:
            row["status"] = "PASS"
    save()
    state = tmp_path / "private"
    digest, _ = preview(state, now=NOW, horizon=8)
    assert "**Selected forecast** ets · ₹130.00/kg" in digest
    assert "`ets · model beats naive`" in digest
    assert "outside 75–85%" not in digest
    for h in (7, 9):
        assert "**Selected forecast** naive" in preview(state, now=NOW, horizon=h)[0]


def test_missing_band_suppresses_alerts_and_preserves_available_point(
    edition, tmp_path
):
    _, bundle, save = edition
    for row in bundle["forecast"]:
        if row["model"] == "naive" and row["h"] == 4:
            row["price_hi"] = None
    save()
    state = tmp_path / "private"
    digest, alerts = preview(state, now=NOW)
    assert "**Selected forecast** naive · ₹120.00/kg" in digest
    assert "**Historical risk range** unavailable" in digest
    assert "Market alerts suppressed" in digest
    assert not alerts and not state.exists()


def test_digest_uses_observed_change_endpoints(edition, tmp_path):
    weekly, _, save = edition
    weekly.loc[CUTOFF - pd.Timedelta(weeks=4), "imputed"] = True
    save()
    digest, alerts = preview(tmp_path / "private", now=NOW)
    assert "1w +20.00%, 4w unavailable, 13w +20.00%" in digest
    assert len(alerts) == 2


@pytest.mark.parametrize(
    "problem", ["stale", "mixed", "missing_file", "imputed_cutoff", "missing_supply"]
)
def test_unsafe_editions_produce_no_market_alerts(edition, tmp_path, problem):
    weekly, bundle, save = edition
    now = NOW
    if problem == "stale":
        now += pd.Timedelta(weeks=1)
        message = "Expected closed week"
    elif problem == "mixed":
        bundle["run_id"] = "different"
        save()
        message = "different run IDs"
    elif problem == "missing_file":
        (save() / "metrics.csv").unlink()
        message = "metrics.csv"
    elif problem == "imputed_cutoff":
        weekly.loc[CUTOFF, "imputed"] = True
        save()
        message = "latest observed weekly cutoff"
    else:
        weekly.loc[CUTOFF, "qty_arrived"] = float("nan")
        save()
        message = "missing auction or supply data"
    state = tmp_path / "private"
    with pytest.raises((ValueError, FileNotFoundError), match=message):
        preview(state, now=now)
    assert not state.exists()
