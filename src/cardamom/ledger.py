"""Issue and settle local forecasts from completed pipeline runs.

Supply the results directory containing runs/<run-id>/manifest.json and snapshot/.
Use issue --origin YYYY-MM-DD --run-id ID for a live issue, omit --run-id to
check for a missing issue, or add --replay to archive forecasts for rehearsal.
Attach completed candidate runs with --research-run-id ID (repeatable).
Use settle --run-id ID with each new data vintage in order of availability.
The first eligible observed price presented to the ledger is permanent.
Use inspect or inspect --prospective to export JSON to stdout.
"""

import argparse
import hashlib
import io
import json
import math
import sqlite3
from contextlib import closing, contextmanager
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import config
from .analytics.forecast import select_forecast
from .dashboard_data import forecast_records
from .eval.manifest import WEEKLY_ISSUE
from .eval.results import run_directory

_SCHEMA = """
CREATE TABLE IF NOT EXISTS issues (
    origin TEXT NOT NULL, status TEXT NOT NULL, run_id TEXT NOT NULL,
    record TEXT NOT NULL, UNIQUE (origin, status, run_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS live_origin ON issues(origin) WHERE status = 'issued';
CREATE TABLE IF NOT EXISTS outcomes (
    origin TEXT NOT NULL, h INTEGER NOT NULL, status TEXT NOT NULL,
    data_version TEXT NOT NULL, record TEXT NOT NULL,
    UNIQUE (origin, h, status, data_version)
);
CREATE UNIQUE INDEX IF NOT EXISTS settled_target
    ON outcomes(origin, h) WHERE status = 'settled';
CREATE TRIGGER IF NOT EXISTS issues_no_update BEFORE UPDATE ON issues
    BEGIN SELECT RAISE(ABORT, 'Issue records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS issues_no_delete BEFORE DELETE ON issues
    BEGIN SELECT RAISE(ABORT, 'Issue records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS outcomes_no_update BEFORE UPDATE ON outcomes
    BEGIN SELECT RAISE(ABORT, 'Outcome records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS outcomes_no_delete BEFORE DELETE ON outcomes
    BEGIN SELECT RAISE(ABORT, 'Outcome records are append-only'); END;
"""


def _json(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone")
    return value.astimezone(timezone.utc)


def _sunday(value):
    week = date.fromisoformat(value)
    if value != week.isoformat() or week.weekday() != 6:
        raise ValueError("Use the Sunday week end in YYYY-MM-DD format")
    return week


def _close(week):
    return datetime.combine(
        week + timedelta(days=1), time.min, ZoneInfo(WEEKLY_ISSUE["timezone"])
    )


class Snapshot:
    """A hash-checked weekly index and its frozen run identity."""

    def __init__(self, results, run_id):
        directory = run_directory(results, run_id)
        self.manifest = json.loads((directory / "manifest.json").read_bytes())
        m = self.manifest
        if m["run_id"] != run_id or m["status"] != "complete" or m["version"] != 1:
            raise ValueError("A completed, matching version 1 run is required")
        self.path = directory / "snapshot"
        self.run_id = run_id
        self.cutoff = _sunday(m["data_through"])
        self.as_of = _utc(m["as_of"])
        self.available = _utc(m["generated_at"])
        if self.available < self.as_of:
            raise ValueError("Run generation precedes its input cutoff")
        weekly = self._read("weekly.csv")
        identity = {
            "weekly_sha256": hashlib.sha256(weekly).hexdigest(),
            "inputs": {
                key: sha
                for key, sha in m["plan"]["inputs"].items()
                if not key.startswith("checkpoint/")
            },
        }
        self.version = hashlib.sha256(_json(identity).encode()).hexdigest()
        self.weekly = pd.read_csv(
            io.BytesIO(weekly), index_col="week_end", parse_dates=["week_end"]
        )
        idx = self.weekly.index
        if (
            not isinstance(idx, pd.DatetimeIndex)
            or idx.empty
            or not idx.is_monotonic_increasing
            or not idx.is_unique
            or idx.tz is not None
            or not (idx == idx.normalize()).all()
            or not (idx.day_of_week == 6).all()
            or idx[-1].date() != self.cutoff
            or self.weekly.imputed.dtype != bool
        ):
            raise ValueError("Invalid weekly index or run cutoff")
        self.replay = m["kind"] in {"deterministic_replay", "offline_refresh"} or bool(
            m.get("replay_of")
        )

    def _read(self, name):
        data = (self.path / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != self.manifest["artifact_sha256"][name]:
            raise ValueError(f"Archived artifact changed: {name}")
        return data

    def forecast_config(self):
        return {
            field: self.manifest["plan"][field]
            for field in ("features", "calibration", "quantiles", "step")
        }

    def forecasts(self):
        bundle = json.loads(self._read("forecast_page.json"))
        m = self.manifest
        plan = m["plan"]
        roster = plan["expected_roster"]
        if (
            bundle.get("forecast_version") != 2
            or bundle.get("models") != roster
            or "naive" not in roster
            or bundle.get("horizon_weeks") != config.HORIZON
            or plan["horizon"] != config.HORIZON
            or set(plan["model_parameters"]) != set(roster)
            or any(
                bundle.get(field) != m[field]
                for field in (
                    "run_id",
                    "data_through",
                    "as_of",
                    "generated_at",
                    "status",
                )
            )
        ):
            raise ValueError("Forecast bundle differs from its run manifest")
        _, forecast, comparison = forecast_records(bundle, self.weekly)
        _, path = select_forecast(forecast, comparison, config.HORIZON)
        chosen = path.set_index("h").model.to_dict()
        gates = {(row["model"], row["h"]): row for row in bundle["comparison"]}
        rows = []
        for row in bundle["forecast"]:
            model, h = row["model"], row["h"]
            displayed = chosen[h] == model
            rows.append(
                {
                    "model": model,
                    "model_config": plan["model_parameters"][model],
                    "h": h,
                    "target_week": (self.cutoff + timedelta(weeks=h)).isoformat(),
                    "price_point": row["price_point"],
                    "price_q10": row["price_lo"],
                    "price_q50": row["price_q50"],
                    "price_q90": row["price_hi"],
                    "p_up": row["p_up"],
                    "gate": gates[model, h],
                    "headline_model": chosen[h],
                    "displayed": displayed,
                    "role": "naive"
                    if model == "naive"
                    else "displayed"
                    if displayed
                    else "research",
                }
            )
        return rows


class Ledger:
    def __init__(self, path, results, *, clock=lambda: datetime.now(timezone.utc)):
        self.path = Path(path)
        self.results = Path(results)
        self.clock = clock

    @contextmanager
    def _write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(_SCHEMA)
            # Serialize the eligibility check and insertion across CLI processes.
            db.execute("BEGIN IMMEDIATE")
            yield db

    def issue(self, origin, run_id=None, *, replay=False, research_run_ids=()):
        week = _sunday(origin)
        closes = _close(week)
        deadline = closes + timedelta(hours=WEEKLY_ISSUE["deadline_hours_after_close"])
        research_run_ids = sorted(set(research_run_ids))
        if replay and not run_id:
            raise ValueError("A replay requires a run ID")
        snapshot = Snapshot(self.results, run_id) if run_id else None
        if snapshot and snapshot.cutoff != week:
            raise ValueError("Run cutoff must equal the requested origin")
        replay = replay or bool(snapshot and snapshot.replay)
        if research_run_ids and (snapshot is None or replay):
            raise ValueError("Research attachments require a live issue run")
        with self._write() as db:
            now = _utc(self.clock())
            saved = db.execute(
                "SELECT record FROM issues WHERE origin = ? AND status = 'issued'",
                (origin,),
            ).fetchone()
            if saved and not replay:
                original = json.loads(saved[0])
                if not run_id or run_id == original["run_id"]:
                    if run_id and research_run_ids != original["research_run_ids"]:
                        raise ValueError(
                            "The first issue already froze its research run IDs"
                        )
                    return original
                status = "conflict"
            elif replay:
                status = "replay"
            elif (
                now >= deadline
                or db.execute(
                    "SELECT 1 FROM issues WHERE origin = ? AND status IN ('late', 'missing')",
                    (origin,),
                ).fetchone()
            ):
                status = "late" if snapshot else "missing"
            elif now < closes:
                status = "pending"
            elif snapshot is None:
                status = "pending"
            else:
                m = snapshot.manifest
                if (
                    m["kind"] != "scheduled_refresh"
                    or m.get("weekly_issue") != WEEKLY_ISSUE
                    or m["plan"]["legacy"]
                    or m["plan"]["step"] != config.BACKTEST_STEP
                    or not closes <= snapshot.as_of <= snapshot.available <= now
                ):
                    raise ValueError(
                        "Live issuance requires an on-time completed official refresh"
                    )
                status = "issued"

            prior = db.execute(
                "SELECT record FROM issues WHERE origin = ? AND status = ? AND run_id = ?",
                (origin, status, run_id or ""),
            ).fetchone()
            if prior:
                return json.loads(prior[0])
            record = {
                "status": status,
                "origin": origin,
                "recorded_at": now.isoformat(),
                "issue_deadline": deadline.isoformat(),
                "run_id": run_id,
                "research_run_ids": research_run_ids,
            }
            if snapshot:
                record.update(
                    data_version=snapshot.version,
                    input_as_of=snapshot.as_of.isoformat(),
                    generated_at=snapshot.available.isoformat(),
                )
            if status in {"issued", "replay"}:
                if snapshot.available > now:
                    raise ValueError("Run snapshot is not available yet")
                price = float(snapshot.weekly.price.iloc[-1])
                if not math.isfinite(price) or price <= 0:
                    raise ValueError("Origin price must be positive and finite")
                record.update(
                    forecasts=snapshot.forecasts(),
                    origin_price=price,
                    forecast_config=snapshot.forecast_config(),
                )
                if status == "issued":
                    self._attach_research(
                        record, snapshot, research_run_ids, closes, now
                    )
                    record["issued_at"] = now.isoformat()
            db.execute(
                "INSERT INTO issues VALUES (?, ?, ?, ?)",
                (origin, status, run_id or "", _json(record)),
            )
            return record

    def _attach_research(self, record, serving, run_ids, closes, now):
        headlines = {row["h"]: row["headline_model"] for row in record["forecasts"]}
        for run_id in run_ids:
            research = Snapshot(self.results, run_id)
            if (
                research.manifest["kind"] != "new_candidate"
                or research.replay
                or research.cutoff != serving.cutoff
                or research.version != serving.version
                or research.manifest["plan"]["step"] != config.BACKTEST_STEP
                or not closes <= research.as_of <= research.available <= now
            ):
                raise ValueError(
                    f"Research run {run_id} does not match the live issue vintage"
                )
            settings = research.forecast_config()
            for row in research.forecasts():
                record["forecasts"].append(
                    {
                        **row,
                        "run_id": run_id,
                        "forecast_config": settings,
                        "headline_model": headlines[row["h"]],
                        "displayed": False,
                        "role": "research",
                    }
                )

    def settle(self, run_id):
        snapshot = Snapshot(self.results, run_id)
        if snapshot.replay:
            raise ValueError("A replay cannot provide prospective outcomes")
        counts = dict.fromkeys(("pending", "missing", "imputed", "settled"), 0)
        with self._write() as db:
            now = _utc(self.clock())
            if snapshot.available > now:
                raise ValueError("Outcome snapshot is not available yet")
            for (saved,) in db.execute(
                "SELECT record FROM issues WHERE status = 'issued'"
            ):
                issue = json.loads(saved)
                origin = issue["origin"]
                settled = {
                    h
                    for (h,) in db.execute(
                        "SELECT h FROM outcomes WHERE origin = ? AND status = 'settled'",
                        (origin,),
                    )
                }
                for forecast in issue["forecasts"]:
                    h, target = forecast["h"], forecast["target_week"]
                    if forecast["role"] != "naive" or h in settled:
                        continue
                    record = self._outcome(snapshot, issue, h, target, now)
                    result = db.execute(
                        """INSERT INTO outcomes VALUES (?, ?, ?, ?, ?)
                           ON CONFLICT(origin, h, status, data_version) DO NOTHING""",
                        (
                            origin,
                            h,
                            record["status"],
                            record.get("data_version", ""),
                            _json(record),
                        ),
                    )
                    counts[record["status"]] += result.rowcount
        return counts

    @staticmethod
    def _outcome(snapshot, issue, h, target, now):
        record = {
            "origin": issue["origin"],
            "h": h,
            "target_week": target,
            "recorded_at": now.isoformat(),
            "status": "pending",
        }
        if snapshot.as_of < _close(_sunday(target)) or snapshot.as_of <= _utc(
            issue["issued_at"]
        ):
            return record
        record.update(
            run_id=snapshot.run_id,
            available_at=snapshot.available.isoformat(),
            data_version=snapshot.version,
        )
        key = pd.Timestamp(target)
        if key not in snapshot.weekly.index:
            record["status"] = "missing"
        elif snapshot.weekly.at[key, "imputed"]:
            record["status"] = "imputed"
        else:
            price = float(snapshot.weekly.at[key, "price"])
            if not math.isfinite(price) or price <= 0:
                raise ValueError("Observed target price must be positive and finite")
            record.update(status="settled", actual_price=price)
        return record

    def inspect(self, *, prospective=False):
        if not self.path.exists():
            return [] if prospective else {"issues": [], "outcomes": []}
        with closing(sqlite3.connect(self.path)) as db:
            if prospective:
                records = db.execute("""
                    SELECT i.record, o.record FROM issues AS i JOIN outcomes AS o
                    ON i.origin = o.origin WHERE i.status = 'issued' AND o.status = 'settled'
                    ORDER BY i.origin, o.h
                """)
                return [
                    {
                        **forecast,
                        "origin": issue["origin"],
                        "origin_price": issue["origin_price"],
                        "issued_at": issue["issued_at"],
                        "run_id": forecast.get("run_id", issue["run_id"]),
                        "forecast_config": forecast.get(
                            "forecast_config", issue["forecast_config"]
                        ),
                        "data_version": issue["data_version"],
                        "outcome": outcome,
                    }
                    for issue_text, outcome_text in records
                    for issue, outcome in [
                        (json.loads(issue_text), json.loads(outcome_text))
                    ]
                    for forecast in issue["forecasts"]
                    if forecast["h"] == outcome["h"]
                ]
            return {
                "issues": [
                    json.loads(row[0])
                    for row in db.execute("SELECT record FROM issues ORDER BY rowid")
                ],
                "outcomes": [
                    json.loads(row[0])
                    for row in db.execute("SELECT record FROM outcomes ORDER BY rowid")
                ],
            }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--db", required=True, type=Path, help="Local SQLite ledger file"
    )
    parser.add_argument("--results", type=Path, default=config.RESULTS_DIR)
    commands = parser.add_subparsers(dest="command", required=True)
    issue = commands.add_parser("issue")
    issue.add_argument("--origin", required=True, help="Sunday in YYYY-MM-DD format")
    issue.add_argument("--run-id")
    issue.add_argument("--replay", action="store_true")
    issue.add_argument("--research-run-id", action="append", default=[])
    settle = commands.add_parser("settle")
    settle.add_argument("--run-id", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument(
        "--prospective",
        action="store_true",
        help="Only issued, settled forecast/outcome pairs",
    )
    args = parser.parse_args()
    ledger = Ledger(args.db, args.results)
    try:
        if args.command == "issue":
            result = ledger.issue(
                args.origin,
                args.run_id,
                replay=args.replay,
                research_run_ids=args.research_run_id,
            )
        elif args.command == "settle":
            result = ledger.settle(args.run_id)
        else:
            result = ledger.inspect(prospective=args.prospective)
    except (OSError, ValueError, KeyError, sqlite3.Error) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")
    print(_json(result))


if __name__ == "__main__":
    main()
