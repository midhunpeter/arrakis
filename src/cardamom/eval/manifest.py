"""Versioned comparison plans and reproducible input identities."""

import hashlib
import json
import subprocess
from importlib import metadata
from pathlib import Path
from uuid import uuid4

from .. import config
from ..models.foundation import Chronos
from ..models.lightgbm import LightGBM
from ..models.ml import DirectRegression, Ensemble
from ..models.statistical import StatisticalForecaster

WEEKLY_ISSUE = {
    "version": 1,
    "week_end": "Sunday",
    "timezone": "Asia/Kolkata",
    "deadline_hours_after_close": 36,
    "deadline_inclusive": False,
}


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def atomic_json(path, value):
    pending = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        pending.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False))
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def input_hashes(raw_path, models, *, store_path=None, through=None):
    raw = Path(raw_path).resolve()
    files = {
        "auction_source": raw,
        "auctioneer_labels": config.ROOT / "data/reference/auctioneers.csv",
    }
    packaged_labels = config.ROOT / "src/cardamom/data/auctioneers.csv"
    if packaged_labels.is_file():
        files["auctioneer_labels"] = packaged_labels
    if (
        store_path is None
        and raw == config.RAW_FILE.resolve()
        and raw.suffix.lower()
        not in {
            ".csv",
            ".xls",
            ".xlsx",
        }
    ):
        store_path = config.RAW_STORE_DIR
    if store_path is not None and through is None:
        files.update({f"store/{p.name}": p for p in store_path.glob("*.parquet")})
    for model in models:
        if isinstance(model, Chronos):
            files.update(
                {
                    f"checkpoint/{p.relative_to(model.model_path)}": p
                    for p in model.model_path.rglob("*")
                    if p.is_file() and ".cache" not in p.parts
                }
            )
    hashes = {key: digest(path) for key, path in files.items()}
    if store_path is not None and through is not None:
        from ..ingest.store import read_store

        rows = read_store(store_path)
        # Regrouping batches during a restore keeps the identity, including repairs.
        closed = rows.loc[rows.date.le(through)] if not rows.empty else rows
        canonical = closed.sort_values(list(closed.columns)).to_csv(
            index=False, date_format="%Y-%m-%d"
        )
        hashes["store/closed-auctions"] = hashlib.sha256(canonical.encode()).hexdigest()
    return hashes


def parameters(model):
    if isinstance(model, (LightGBM, StatisticalForecaster)):
        return model.trial_parameters
    if isinstance(model, DirectRegression):
        estimator = model.make_estimator()
        steps = getattr(estimator, "steps", [(model.name, estimator)])
        return {
            name: {"class": type(step).__name__, **step.get_params(deep=False)}
            for name, step in steps
        }
    if isinstance(model, Ensemble):
        return {
            "aggregation": "arithmetic_mean",
            "members": {m.name: parameters(m) for m in model.members},
        }
    if isinstance(model, Chronos):
        return {
            "checkpoint": str(model.model_path),
            "device": model.device,
            "dtype": "float32",
            "quantiles": [0.1, 0.5, 0.9],
        }
    if model.name == "naive":
        return {}
    attr = {"drift": "window", "momentum": "lookback", "seasonal_naive": "period"}[
        model.name
    ]
    return {attr: getattr(model, attr)}


def code_identity():
    def git(*args):
        return subprocess.run(
            ["git", "--no-optional-locks", *args],
            cwd=config.ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    sources = sorted((config.ROOT / "src/cardamom").rglob("*.py"))
    source_hashes = {str(p.relative_to(config.ROOT)): digest(p) for p in sources}
    try:
        revision, dirty = (
            git("rev-parse", "HEAD"),
            bool(
                git("status", "--porcelain", "--", "src", "uv.lock", "pyproject.toml")
            ),
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        revision, dirty = None, None
    return {
        "revision": revision,
        "dirty": dirty,
        "dirty_scope": ["src", "uv.lock", "pyproject.toml"],
        "source_sha256": source_hashes,
        "lock_sha256": digest(config.ROOT / "uv.lock"),
    }


def comparison_plan(
    raw_path, models, roster, step, legacy, *, store_path=None, through=None
):
    windows = config.BACKTEST_WINDOWS
    packages = [
        "pandas",
        "numpy",
        "scikit-learn",
        "scipy",
        "pyarrow",
        "pandera",
        "openpyxl",
    ]
    if any(isinstance(m, StatisticalForecaster) for m in models):
        packages.append("statsforecast")
    if any(isinstance(m, LightGBM) for m in models):
        packages.append("lightgbm")
    if any(isinstance(m, Chronos) for m in models):
        packages.extend(["torch", "chronos-forecasting"])
    versions = {}
    for name in packages:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    plan = {
        "code": code_identity(),
        "packages": versions,
        "inputs": input_hashes(
            raw_path, models, store_path=store_path, through=through
        ),
        "expected_roster": roster,
        "model_parameters": {m.name: parameters(m) for m in models},
        "legacy": legacy,
        "windows": {"recent_3y": windows["recent_3y"]} if legacy else windows,
        "already_inspected_windows": list(windows),
        "step": step,
        "horizon": config.HORIZON,
        "min_train_weeks": config.MIN_TRAIN_WEEKS,
        "research_focus_weeks": 4,
        "trial_budget": len(roster),
        "configurations_per_model": 1,
        "target": "log(P[t+h]/P[t]), Sunday volume-weighted price in INR/kg",
        "missingness": "Skip imputed origins and targets. Exclude missing training features and imputed label endpoints. Zero-fill missing latest regression features.",
        "features": "auction-features-v1",
        "calibration": "recent-residual-v0"
        if legacy
        else "frozen-pre-window-residual-v1",
        "quantiles": [config.INTERVAL[0], 0.5, config.INTERVAL[1]],
        "decision_rule": "legacy reference only"
        if legacy
        else "Positive skill and 75-85% coverage in both windows per horizon. Favorable DM reported separately. Rank by recent skill, longer skill, then name. Default to naive.",
    }
    if through is not None:
        plan["data_limit"] = through.date().isoformat()
    return json.loads(json.dumps(plan, allow_nan=False))


def _check_keys(frame, expected):
    import pandas as pd

    keys = pd.MultiIndex.from_frame(frame[list(expected.names)])
    if not keys.is_unique or not keys.sort_values().equals(expected.sort_values()):
        raise ValueError("Incomplete or unexpected comparison keys")


def validate_evaluation(plan, weekly, backtests, reported, calibrations):
    """Require the exact eligible pairs on the frozen origin grid for every model."""
    import numpy as np
    import pandas as pd

    from .backtest import backtest_start

    names = plan["expected_roster"]
    horizons = range(1, plan["horizon"] + 1)
    pairs = pd.MultiIndex.from_product([names, horizons], names=["model", "h"])

    def check_cases(frame, series, settings):
        first = backtest_start(series, **settings)
        indices = range(first, len(series) - 1, plan["step"])
        observed = ~series.imputed.to_numpy()
        cases = [
            (series.index[i], series.index[i + h], h, name)
            for i in indices
            if observed[i]
            for h in horizons
            if i + h < len(series) and observed[i + h]
            for name in names
        ]
        _check_keys(
            frame,
            pd.MultiIndex.from_tuples(
                cases, names=["origin", "target_week", "h", "model"]
            ),
        )
        if not np.isfinite(frame[["pred_change", "actual_change"]]).all().all():
            raise ValueError("Incomplete point predictions")

    if set(backtests) != set(plan["windows"]) or set(reported.window) != set(backtests):
        raise ValueError("Incomplete evaluation windows")
    for window, settings in plan["windows"].items():
        scores = reported[reported.window.eq(window)]
        _check_keys(scores, pairs)
        bt = backtests[window]
        check_cases(bt, weekly, settings)
        if not plan["legacy"]:
            calibration = calibrations[window]
            check_cases(
                calibration, weekly.iloc[: backtest_start(weekly, **settings)], {}
            )
            if (
                calibration.target_week.max() >= bt.origin.min()
                or not np.isfinite(bt[["q10", "q50", "q90"]]).all().all()
                or not scores.n.eq(scores.dm_n).all()
                or not scores.n.eq(scores.interval_n).all()
            ):
                raise ValueError("Incomplete paired evaluation or calibration")


def validate_comparison(plan, weekly, backtests, reported, forecast, calibrations):
    import numpy as np
    import pandas as pd

    pairs = pd.MultiIndex.from_product(
        [plan["expected_roster"], range(1, plan["horizon"] + 1)], names=["model", "h"]
    )
    _check_keys(forecast, pairs)
    if (
        not np.isfinite(forecast[["price_med", "price_lo", "price_hi", "p_up"]])
        .all()
        .all()
    ):
        raise ValueError("Incomplete forecast")
    validate_evaluation(plan, weekly, backtests, reported, calibrations)
