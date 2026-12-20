import hashlib
import json

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from cardamom import config
from cardamom.analytics.forecast import path_labels, select_forecast
from cardamom.dashboard_data import load_forecast_data
from tests.helpers import synthetic_weekly


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ARTIFACT_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    config.ARTIFACT_DIR.mkdir()
    config.PROCESSED_DIR.mkdir()
    weekly = synthetic_weekly(24)
    cutoff = weekly.index[-1]
    history = config.PROCESSED_DIR / "weekly.csv"
    weekly.to_csv(history)
    meta = {
        "run_id": "fixture",
        "status": "complete",
        "manifest_version": 1,
        "data_through": cutoff.date().isoformat(),
        "generated_at": "2026-12-19T06:00:00+00:00",
        "models": ["naive", "ets"],
        "horizon_weeks": 12,
    }
    bundle = {
        **meta,
        "forecast_version": 2,
        "nominal_coverage": 0.8,
        "forecast": [],
        "comparison": [],
    }
    for h in range(1, 13):
        for model in meta["models"]:
            bundle["forecast"].append(
                {
                    "model": model,
                    "h": h,
                    "week_end": (cutoff + pd.Timedelta(weeks=h)).isoformat(),
                    "price_point": 1000 if model == "naive" else 1100,
                    "price_q50": 1020 if model == "naive" else 1120,
                    "price_lo": 940,
                    "price_hi": 1190,
                    "p_up": 0.6,
                    "p_up_lo": 0.4,
                    "p_up_hi": 0.75,
                    "calibration_n": 37,
                }
            )
            score = {"model": model, "h": h, "status": "FAIL"}
            for window, calibration, scored, coverage in [
                ("recent_3y", 37, 39, 0.89),
                ("since_2020", 17, 83, 0.80),
            ]:
                score.update(
                    {
                        f"skill_vs_naive_{window}": 0.01,
                        f"dm_pvalue_{window}": 0.15,
                        f"coverage_80_{window}": coverage,
                        f"calibration_n_{window}": calibration,
                        f"scored_n_{window}": scored,
                        f"interval_n_{window}": scored,
                    }
                )
            bundle["comparison"].append(score)

    def save():
        path = config.ARTIFACT_DIR / "forecast_page.json"
        path.write_text(json.dumps(bundle))
        paths = [history, path]
        for name in ("backtest.csv", "metrics.csv", "forecast.csv"):
            file = config.ARTIFACT_DIR / name
            file.write_text("fixture\n")
            paths.append(file)
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        (config.ARTIFACT_DIR / "meta.json").write_text(
            json.dumps({**meta, "files": hashes})
        )

    save()
    return bundle, save


def forecast_app():
    return AppTest.from_file(str(config.ROOT / "app/pages/forecast.py")).run()


def test_week_eight_only_uses_ets_at_eight(snapshot):
    bundle, save = snapshot
    for row in bundle["comparison"]:
        if row["model"] == "ets" and row["h"] == 8:
            row["status"] = "PASS"
            row["coverage_80_recent_3y"] = 0.8
    save()
    _, _, forecast, comparison = load_forecast_data()
    model, path = select_forecast(forecast, comparison, 9)
    assert model == "naive"
    assert path.model.tolist() == ["naive"] * 7 + ["ets", "naive"]
    assert path_labels(path) == ["Weeks 1–7 · naive", "Week 8 · ets", "Week 9 · naive"]

    app = forecast_app()
    app.select_slider[0].set_value(8).run()
    assert not app.exception
    assert any("ets · model beats naive" in item.value for item in app.markdown)
    assert "Weeks 1–7 · naive · Week 8 · ets" in [c.value for c in app.caption]
    chart = json.loads(app.get("plotly_chart")[0].proto.spec)
    points = next(trace for trace in chart["data"] if trace["name"] == "Model point")
    assert points["customdata"] == ["Observed"] + ["naive"] * 7 + ["ets"]
    assert "outside 75–85%" not in " ".join(w.value for w in app.warning)


def test_no_passes_uses_naive_with_coverage_warning(snapshot):
    app = forecast_app()
    app.select_slider[0].set_value(4).run()
    assert not app.exception
    assert any(
        item.value == ":gray-badge[no demonstrated edge, showing naive + risk band]"
        for item in app.markdown
    )
    assert "outside 75–85% for recent_3y (89.00%)" in app.warning[0].value
    by_label = {metric.label: metric.value for metric in app.metric}
    assert by_label["Model point"] == "₹1,000.00/kg"
    assert by_label["Residual-adjusted q50"] == "₹1,020.00/kg"
    assert "scored forecasts 39" in " ".join(c.value for c in app.caption)
    assert "Approximate 95% range 40.0% to 75.0%" in [c.value for c in app.caption]
    assert "Nominal 80% historical risk range" in " ".join(c.value for c in app.caption)
    assert "89.0% observed" == by_label["recent_3y"]
    assert "80.0% observed" == by_label["since_2020"]


def test_missing_bounds_does_not_draw_a_band(snapshot):
    bundle, save = snapshot
    bundle["forecast"][0].update(price_lo=None, price_hi=None)
    save()
    app = forecast_app()
    assert not app.exception
    assert "risk bounds are unavailable" in app.warning[0].value
    chart = json.loads(app.get("plotly_chart")[0].proto.spec)
    assert not any("historical risk band" in trace["name"] for trace in chart["data"])


def test_same_cutoff_different_run_is_rejected_even_with_matching_hash(snapshot):
    bundle, save = snapshot
    bundle["run_id"] = "other"
    save()
    with pytest.raises(ValueError, match="different run IDs"):
        load_forecast_data()
    app = forecast_app()
    assert not app.exception
    assert "different run IDs" in app.warning[0].value
    assert not app.get("plotly_chart")


def test_missing_naive_makes_the_path_unavailable(snapshot):
    bundle, save = snapshot
    for key in ("forecast", "comparison"):
        bundle[key] = [row for row in bundle[key] if row["model"] != "naive"]
    bundle["models"][:] = ["ets"]
    save()
    app = forecast_app()
    assert not app.exception
    assert "A naive forecast is unavailable at week 1." == app.warning[0].value
    assert not app.get("plotly_chart")


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda b: b["forecast"][0].pop("price_q50"), "missing forecast fields"),
        (
            lambda b: b["comparison"][0].pop("scored_n_since_2020"),
            "missing comparison fields",
        ),
        (lambda b: b["forecast"][0].update(week_end=b["data_through"]), "target weeks"),
    ],
)
def test_invalid_bundle_is_rejected(snapshot, mutate, message):
    bundle, save = snapshot
    mutate(bundle)
    save()
    with pytest.raises(ValueError, match=message):
        load_forecast_data()
