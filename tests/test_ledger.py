import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from cardamom import config
from cardamom.eval.manifest import WEEKLY_ISSUE, digest
from cardamom.ledger import Ledger

ORIGIN = "2027-01-03"
TARGET = "2027-01-10"
ON_TIME = "2027-01-04T09:00:00+05:30"
DEADLINE = "2027-01-05T12:00:00+05:30"
TARGET_CLOSED = "2027-01-11T00:00:00+05:30"


@pytest.fixture
def local(tmp_path):
    class Clock:
        now = ON_TIME

        def __call__(self):
            return datetime.fromisoformat(self.now)

    clock = Clock()
    return Ledger(tmp_path / "ledger.sqlite", tmp_path, clock=clock), clock


def archive(
    root, run_id, weeks, as_of=ON_TIME, *, kind="scheduled_refresh", forecast=True
):
    directory = Path(root) / "runs" / run_id
    snapshot = directory / "snapshot"
    snapshot.mkdir(parents=True)
    prices = pd.DataFrame(weeks, columns=["week_end", "price", "imputed"])
    prices.to_csv(snapshot / "weekly.csv", index=False)
    roster = ["naive", "selected", "research"]
    manifest = {
        "run_id": run_id,
        "version": 1,
        "kind": kind,
        "status": "complete",
        "weekly_issue": WEEKLY_ISSUE,
        "as_of": as_of,
        "generated_at": as_of,
        "data_through": weeks[-1][0],
        "plan": {
            "expected_roster": roster,
            "model_parameters": {model: {"parameter": model} for model in roster},
            "inputs": {"auction_source": digest(snapshot / "weekly.csv")},
            "step": config.BACKTEST_STEP,
            "legacy": False,
            "horizon": config.HORIZON,
            "features": "auction-features-v1",
            "calibration": "frozen-pre-window-residual-v1",
            "quantiles": [0.1, 0.5, 0.9],
        },
    }
    if forecast:
        bundle = {
            **manifest,
            "models": roster,
            "forecast_version": 2,
            "horizon_weeks": config.HORIZON,
            "nominal_coverage": 0.8,
            "forecast": [],
            "comparison": [],
        }
        point = weeks[-1][1]
        for model in roster:
            for h in range(1, config.HORIZON + 1):
                bundle["forecast"].append(
                    {
                        "model": model,
                        "h": h,
                        "week_end": (
                            date.fromisoformat(weeks[-1][0]) + timedelta(weeks=h)
                        ).isoformat(),
                        "price_point": point,
                        "price_lo": point - 10,
                        "price_q50": point + 1,
                        "price_hi": point + 10,
                        "p_up": 0.4,
                        "p_up_lo": 0.2,
                        "p_up_hi": 0.6,
                        "calibration_n": 10,
                    }
                )
                bundle["comparison"].append(
                    {
                        "model": model,
                        "h": h,
                        "status": "PASS" if (model, h) == ("selected", 8) else "FAIL",
                        **{
                            f"{field}_{window}": value
                            for field, value in [
                                ("skill_vs_naive", 0.1),
                                ("dm_pvalue", 0.4),
                                ("coverage_80", 0.8),
                                ("calibration_n", 10),
                                ("scored_n", 20),
                                ("interval_n", 20),
                            ]
                            for window in config.BACKTEST_WINDOWS
                        },
                    }
                )
        (snapshot / "forecast_page.json").write_text(json.dumps(bundle))
    manifest["artifact_sha256"] = {p.name: digest(p) for p in snapshot.iterdir()}
    (directory / "manifest.json").write_text(json.dumps(manifest))
    return snapshot


def test_first_live_issue_wins_and_preserves_all_roles(local):
    ledger, clock = local
    archive(ledger.results, "first", [(ORIGIN, 100, False)])
    archive(ledger.results, "revision", [(ORIGIN, 120, False)])
    clock.now = "2027-01-03T23:59:59+05:30"
    assert ledger.issue(ORIGIN)["status"] == "pending"
    clock.now = ON_TIME
    original = ledger.issue(ORIGIN, "first")
    assert original["status"] == "issued"
    assert original["issue_deadline"] == DEADLINE
    assert original["issued_at"] == "2027-01-04T03:30:00+00:00"
    assert original["origin_price"] == 100
    assert len(original["forecasts"]) == 36
    rows = {(row["model"], row["h"]): row for row in original["forecasts"]}
    naive = rows["naive", 1]
    assert (naive["role"], naive["displayed"], naive["target_week"]) == (
        "naive",
        True,
        TARGET,
    )
    assert [
        naive[k] for k in ("price_point", "price_q10", "price_q50", "price_q90", "p_up")
    ] == [100, 90, 101, 110, 0.4]
    assert rows["selected", 8]["displayed"]
    assert rows["selected", 8]["gate"]["status"] == "PASS"
    assert rows["selected", 7]["headline_model"] == "naive"
    assert rows["research", 8]["role"] == "research"
    assert rows["research", 8]["model_config"] == {"parameter": "research"}
    assert rows["research", 8]["headline_model"] == "selected"

    clock.now = "2027-01-11T09:00:00+05:30"
    assert ledger.issue(ORIGIN, "first") == original
    conflict = ledger.issue(ORIGIN, "revision")
    assert conflict["status"] == "conflict"
    assert conflict["data_version"] != original["data_version"]
    assert ledger.issue(ORIGIN, "revision") == conflict
    assert ledger.issue(ORIGIN) == original
    assert [row["status"] for row in ledger.inspect()["issues"]] == [
        "pending",
        "issued",
        "conflict",
    ]


def test_missing_late_and_replay_never_produce_prospective_pairs(local):
    ledger, clock = local
    for run_id, kind in (
        ("regular", "scheduled_refresh"),
        ("replay", "deterministic_replay"),
    ):
        archive(ledger.results, run_id, [(ORIGIN, 100, False)], kind=kind)
    assert ledger.issue(ORIGIN, "replay")["status"] == "replay"
    clock.now = DEADLINE
    assert ledger.issue(ORIGIN)["status"] == "missing"
    late = ledger.issue(ORIGIN, "regular")
    assert late["status"] == "late"
    assert "forecasts" not in late and "issued_at" not in late
    assert ledger.issue(ORIGIN, "regular") == late
    assert ledger.issue(ORIGIN, "regular", replay=True)["status"] == "replay"
    clock.now = ON_TIME
    assert ledger.issue(ORIGIN, "regular") == late

    clock.now = TARGET_CLOSED
    archive(
        ledger.results,
        "observed",
        [(ORIGIN, 100, False), (TARGET, 110, False)],
        TARGET_CLOSED,
    )
    with pytest.raises(ValueError, match="replay cannot provide"):
        ledger.settle("replay")
    assert sum(ledger.settle("observed").values()) == 0
    assert ledger.inspect(prospective=True) == []


def test_separate_frozen_candidate_keeps_serving_headline_and_uses_same_vintage(local):
    ledger, clock = local
    archive(ledger.results, "serving", [(ORIGIN, 100, False)])
    archive(ledger.results, "candidate", [(ORIGIN, 100, False)], kind="new_candidate")
    archive(ledger.results, "revision", [(ORIGIN, 120, False)], kind="new_candidate")
    with pytest.raises(ValueError, match="does not match the live issue vintage"):
        ledger.issue(ORIGIN, "serving", research_run_ids=["candidate", "revision"])
    assert ledger.inspect()["issues"] == []

    issue = ledger.issue(ORIGIN, "serving", research_run_ids=["candidate"])
    assert ledger.issue(ORIGIN, "serving", research_run_ids=["candidate"]) == issue
    with pytest.raises(ValueError, match="already froze its research run IDs"):
        ledger.issue(ORIGIN, "serving")
    attached = [row for row in issue["forecasts"] if row.get("run_id") == "candidate"]
    assert len(attached) == 36
    assert all(row["role"] == "research" and not row["displayed"] for row in attached)
    assert {row["headline_model"] for row in attached if row["h"] == 1} == {"naive"}
    assert {row["headline_model"] for row in attached if row["h"] == 8} == {"selected"}

    clock.now = TARGET_CLOSED
    archive(
        ledger.results,
        "observed",
        [(ORIGIN, 100, False), (TARGET, 110, False)],
        TARGET_CLOSED,
    )
    assert ledger.settle("observed")["settled"] == 1
    pairs = ledger.inspect(prospective=True)
    assert len(pairs) == 6
    assert {pair["run_id"] for pair in pairs} == {"serving", "candidate"}


def test_settlement_requires_mature_observed_snapshot_and_freezes_prices(local):
    ledger, clock = local
    archive(ledger.results, "first", [(ORIGIN, 100, False)])
    issue = ledger.issue(ORIGIN, "first")
    ledger.issue(ORIGIN, "first", replay=True)

    before_close = "2027-01-10T23:59:59+05:30"
    early_weeks = [(ORIGIN, 999, False), (TARGET, 200, False)]
    archive(ledger.results, "early", early_weeks, before_close, forecast=False)
    archive(ledger.results, "observed", early_weeks, TARGET_CLOSED, forecast=False)
    clock.now = before_close
    with pytest.raises(ValueError, match="not available yet"):
        ledger.settle("observed")
    assert ledger.settle("early")["pending"] == 12
    assert sum(ledger.settle("early").values()) == 0
    assert ledger.inspect(prospective=True) == []

    clock.now = TARGET_CLOSED
    assert sum(ledger.settle("early").values()) == 0
    archive(
        ledger.results, "missing", [(ORIGIN, 100, False)], TARGET_CLOSED, forecast=False
    )
    assert ledger.settle("missing")["missing"] == 1
    archive(
        ledger.results,
        "imputed",
        [(ORIGIN, 100, False), (TARGET, 999, True)],
        TARGET_CLOSED,
        forecast=False,
    )
    assert ledger.settle("imputed")["imputed"] == 1
    assert ledger.inspect(prospective=True) == []
    assert ledger.settle("observed")["settled"] == 1
    assert sum(ledger.settle("observed").values()) == 0
    original = ledger.inspect()
    prospective = ledger.inspect(prospective=True)
    assert len(prospective) == 3
    assert {row["model"] for row in prospective} == {"naive", "selected", "research"}
    for pair in prospective:
        assert pair["run_id"] == "first" and pair["origin_price"] == 100
        assert pair["data_version"] == issue["data_version"]
        outcome = pair["outcome"]
        assert outcome["actual_price"] == 200
        assert outcome["run_id"] == "observed"
        assert outcome["data_version"] != issue["data_version"]
    assert [row["status"] for row in original["outcomes"] if row["h"] == 1] == [
        "pending",
        "missing",
        "imputed",
        "settled",
    ]

    clock.now = "2027-01-12T00:00:00+05:30"
    archive(
        ledger.results,
        "revision",
        [(ORIGIN, 777, False), (TARGET, 300, False)],
        clock.now,
        forecast=False,
    )
    assert sum(ledger.settle("revision").values()) == 0
    assert ledger.inspect() == original
    assert ledger.inspect(prospective=True) == prospective
    with sqlite3.connect(ledger.path) as db:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("DELETE FROM outcomes WHERE status = 'settled'")


def test_live_issue_rejects_changed_or_nonofficial_snapshots(local):
    ledger, _ = local
    snapshot = archive(ledger.results, "altered", [(ORIGIN, 100, False)])
    (snapshot / "forecast_page.json").write_text("{}")
    with pytest.raises(ValueError, match="Archived artifact changed"):
        ledger.issue(ORIGIN, "altered")
    archive(ledger.results, "candidate", [(ORIGIN, 100, False)], kind="new_candidate")
    with pytest.raises(ValueError, match="official refresh"):
        ledger.issue(ORIGIN, "candidate")
    archive(
        ledger.results, "partial", [(ORIGIN, 100, False)], "2027-01-03T23:59:59+05:30"
    )
    with pytest.raises(ValueError, match="official refresh"):
        ledger.issue(ORIGIN, "partial")
    assert ledger.inspect() == {"issues": [], "outcomes": []}


def test_concurrent_issues_keep_one_live_record(local):
    ledger, _ = local
    archive(ledger.results, "first", [(ORIGIN, 100, False)])
    archive(ledger.results, "second", [(ORIGIN, 200, False)])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda run_id: ledger.issue(ORIGIN, run_id), ["first", "second"])
        )
    assert {r["status"] for r in results} == {"issued", "conflict"}
    with sqlite3.connect(ledger.path) as db:
        assert db.execute(
            "SELECT COUNT(*) FROM issues WHERE status = 'issued'"
        ).fetchone() == (1,)
