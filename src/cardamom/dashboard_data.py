"""Read the precomputed files used by the dashboard."""

import hashlib
import io
import json
from numbers import Real

import numpy as np
import pandas as pd

from . import config


def _load_metadata() -> dict:
    if (config.ARTIFACT_DIR / ".publishing.json").exists():
        raise ValueError("A snapshot publication is incomplete")
    return json.loads((config.ARTIFACT_DIR / "meta.json").read_text(encoding="utf-8"))


def _snapshot_file(path, meta):
    data = path.read_bytes()
    if meta.get("run_id") and (
        meta.get("manifest_version") != 1
        or meta.get("status") != "complete"
        or hashlib.sha256(data).hexdigest() != meta.get("files", {}).get(path.name)
    ):
        raise ValueError(f"Artifact {path.name} does not match the completed run")
    return io.BytesIO(data)


def load_weekly_data() -> tuple[pd.DataFrame, dict]:
    meta = _load_metadata()
    weekly = pd.read_csv(
        _snapshot_file(config.PROCESSED_DIR / "weekly.csv", meta),
        index_col="week_end",
        parse_dates=["week_end"],
    )
    if weekly.empty:
        raise ValueError("The weekly index has no rows.")
    return weekly, meta


def load_overview_data() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    weekly, meta = load_weekly_data()
    daily = pd.read_csv(
        _snapshot_file(config.PROCESSED_DIR / "daily.csv", meta),
        index_col="date",
        parse_dates=["date"],
    )
    return weekly, daily, meta


def load_auctioneer_data() -> tuple[pd.DataFrame, dict]:
    """Load auction rows whose short labels were assigned by the pipeline."""
    meta = _load_metadata()
    auctions = pd.read_csv(
        _snapshot_file(config.PROCESSED_DIR / "auctions_clean.csv", meta),
        parse_dates=["date"],
    )
    return auctions, meta


def load_quality_report() -> pd.DataFrame:
    return pd.read_csv(
        _snapshot_file(config.ARTIFACT_DIR / "data_quality.csv", _load_metadata()),
        dtype={
            "row": "Int64",
            "weeks": "Int64",
            "row_count": "Int64",
            "value": str,
            "original": str,
        },
        parse_dates=["date", "first_date", "last_date"],
    )


def _forecast_records(bundle, weekly):
    version = bundle.get("forecast_version", 1)
    if version not in (1, 2):
        raise ValueError("Unsupported forecast bundle version")
    if version == 2 and not bundle.get("run_id"):
        raise ValueError("Forecast bundle is missing its run ID")
    cutoff = weekly.index[-1]
    if (
        not {"price", "imputed"} <= set(weekly)
        or not isinstance(cutoff, pd.Timestamp)
        or cutoff.day_of_week != 6
    ):
        raise ValueError(
            "Forecast history requires a Sunday cutoff, price and imputation flag"
        )
    if pd.Timestamp(bundle.get("data_through")) != cutoff or weekly.imputed.iloc[-1]:
        raise ValueError("The forecast requires the latest observed weekly cutoff")
    if not isinstance(bundle.get("generated_at"), str) or pd.isna(
        pd.Timestamp(bundle["generated_at"])
    ):
        raise ValueError("Forecast bundle is missing its generation timestamp")

    point = "price_point" if version == 2 else "price_med"
    uncertainty = [
        "price_lo",
        "price_hi",
        "p_up",
        "p_up_lo",
        "p_up_hi",
        "calibration_n",
    ]
    fields = ["skill_vs_naive", "dm_pvalue", "coverage_80"]
    counts = ["calibration_n", "scored_n", "interval_n"]

    def records(key, required):
        rows = bundle.get(key)
        if (
            not isinstance(rows, list)
            or not rows
            or any(
                not isinstance(row, dict) or not required.issubset(row) for row in rows
            )
        ):
            raise ValueError(f"Forecast bundle has missing {key} fields")
        if any(
            type(row["h"]) is not int
            or not 1 <= row["h"] <= config.HORIZON
            or not isinstance(row["model"], str)
            or not row["model"]
            for row in rows
        ):
            raise ValueError(f"Forecast bundle has invalid {key} keys")
        frame = pd.DataFrame(rows)
        if frame.duplicated(["model", "h"]).any():
            raise ValueError(f"Forecast bundle has duplicate {key} keys")
        return frame

    comparison_fields = {
        f"{field}_{window}"
        for window in config.BACKTEST_WINDOWS
        for field in fields + (counts if version == 2 else [])
    }
    forecast = records(
        "forecast",
        {"model", "h", "week_end", point, *uncertainty}
        | ({"price_q50"} if version == 2 else set()),
    )
    comparison = records("comparison", {"model", "h", "status", *comparison_fields})
    if (
        set(forecast[["model", "h"]].itertuples(index=False, name=None))
        != set(comparison[["model", "h"]].itertuples(index=False, name=None))
        or not comparison.status.isin(["PASS", "FAIL"]).all()
    ):
        raise ValueError("Forecast paths and gate records do not agree")

    for frame, columns in [
        (forecast, [point, *uncertainty, *(["price_q50"] if version == 2 else [])]),
        (comparison, comparison_fields),
    ]:
        for name in columns:
            if (
                not frame[name]
                .dropna()
                .map(
                    lambda v: (
                        isinstance(v, Real)
                        and not isinstance(v, bool)
                        and np.isfinite(v)
                    )
                )
                .all()
            ):
                raise ValueError(f"Invalid numeric forecast field {name}")

    forecast["week_end"] = pd.to_datetime(forecast["week_end"], format="ISO8601")
    if not forecast.week_end.eq(cutoff + pd.to_timedelta(forecast.h, unit="W")).all():
        raise ValueError(
            "Forecast target weeks are inconsistent with the weekly cutoff"
        )
    if forecast[point].isna().any() or forecast[point].le(0).any():
        raise ValueError("Forecast bundle is missing a valid model point")

    nominal = bundle.get(
        "nominal_coverage",
        config.INTERVAL[1] - config.INTERVAL[0] if version == 1 else None,
    )
    if not isinstance(nominal, Real) or not 0 < nominal < 1:
        raise ValueError("Forecast bundle is missing nominal coverage")
    if version == 1:
        forecast = forecast.rename(columns={point: "price_point"}).assign(
            price_q50=np.nan
        )
        for window in config.BACKTEST_WINDOWS:
            for count in counts:
                comparison[f"{count}_{window}"] = np.nan
        comparison["calibration_n_recent_3y"] = comparison.join(
            forecast.set_index(["model", "h"])["calibration_n"], on=["model", "h"]
        )["calibration_n"]
    else:
        expected = pd.MultiIndex.from_product(
            [bundle.get("models", []), range(1, config.HORIZON + 1)]
        )
        if not expected.is_unique or not pd.MultiIndex.from_frame(
            forecast[["model", "h"]]
        ).sort_values().equals(expected.sort_values()):
            raise ValueError(
                "Forecast bundle does not match its expected roster and horizons"
            )
    return {**bundle, "nominal_coverage": nominal}, forecast, comparison


def load_forecast_data() -> tuple[pd.DataFrame, dict, pd.DataFrame, pd.DataFrame]:
    weekly, meta = load_weekly_data()
    bundle = json.load(_snapshot_file(config.ARTIFACT_DIR / "forecast_page.json", meta))
    if not isinstance(bundle, dict) or bundle.get("run_id") != meta.get("run_id"):
        raise ValueError("Forecast bundle and metadata have different run IDs")
    if meta.get("run_id"):
        for field in (
            "status",
            "models",
            "horizon_weeks",
            "data_through",
            "generated_at",
        ):
            if bundle.get(field) != meta.get(field):
                raise ValueError(
                    f"Forecast bundle and run metadata disagree on {field}"
                )
        for name in ("backtest.csv", "metrics.csv", "forecast.csv"):
            _snapshot_file(config.ARTIFACT_DIR / name, meta)
    if pd.Timestamp(meta.get("data_through")) != weekly.index[-1]:
        raise ValueError("Published metadata has a different weekly cutoff")
    if meta != _load_metadata():
        raise ValueError("Published metadata changed during the forecast read")
    bundle, forecast, comparison = _forecast_records(bundle, weekly)
    return weekly, bundle, forecast, comparison
