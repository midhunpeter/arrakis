import json
from pathlib import Path

import pandas as pd
import pytest

from cardamom import config, pipeline
from cardamom.dashboard_data import load_forecast_data
from cardamom.eval.manifest import WEEKLY_ISSUE, digest


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    for attribute in ("PROCESSED_DIR", "ARTIFACT_DIR", "RESULTS_DIR"):
        monkeypatch.setattr(config, attribute, tmp_path / attribute.lower())
    return tmp_path


def manifest(run_id):
    return json.loads(
        (config.RESULTS_DIR / "runs" / run_id / "manifest.json").read_text()
    )


def refresh(run_id, **kwargs):
    return pipeline.run(
        model_names=["momentum"], run_id=run_id, verbose=False, **kwargs
    )


def test_replay_retry_and_same_date_mixed_artifacts(isolated, monkeypatch):
    refresh("first", run_kind="scheduled_refresh")
    first = manifest("first")
    assert first["status"] == "complete" and first["version"] == 1
    assert first["weekly_issue"] == WEEKLY_ISSUE
    plan = first["plan"]
    assert plan["research_focus_weeks"] == 4 and plan["horizon"] == 12
    assert plan["already_inspected_windows"] == list(config.BACKTEST_WINDOWS)
    assert plan["model_parameters"]["momentum"] == {"lookback": 13}
    assert plan["inputs"]["auction_source"] == digest(config.RAW_FILE)
    assert plan["code"]["revision"] and isinstance(plan["code"]["dirty"], bool)

    refresh("replay", replay_of="first")
    replay = manifest("replay")
    assert replay["status"] == "complete" and replay["kind"] == "deterministic_replay"
    assert replay["as_of"] == first["as_of"]
    assert {k: v for k, v in first["files"].items() if k.endswith(".csv")} == {
        k: v for k, v in replay["files"].items() if k.endswith(".csv")
    }

    def fail_if_rescored(*args, **kwargs):
        pytest.fail("Completed retry rescored the comparison")

    monkeypatch.setattr(pipeline, "_evaluate", fail_if_rescored)
    refresh("first", run_kind="scheduled_refresh")
    trials = pd.read_csv(config.RESULTS_DIR / "trials.csv")
    assert trials[["run_id", "model"]].values.tolist() == [
        ["first", "naive"],
        ["first", "momentum"],
    ]
    _, meta, _, _ = load_forecast_data()
    assert meta["run_id"] == "first"
    foreign = config.RESULTS_DIR / "runs/replay/snapshot/forecast_page.json"
    assert json.loads(foreign.read_text())["data_through"] == meta["data_through"]
    (config.ARTIFACT_DIR / foreign.name).write_bytes(foreign.read_bytes())
    with pytest.raises(ValueError, match="does not match the completed run"):
        load_forecast_data()


def test_plan_validation_and_refresh_roster(isolated, monkeypatch):
    original = pipeline._evaluate

    def observed_evaluation(*args, **kwargs):
        planned = manifest("scheduled")
        assert planned["status"] == "planned"
        assert planned["plan"]["expected_roster"] == ["naive", "momentum"]
        return original(*args, **kwargs)

    monkeypatch.setattr(pipeline, "_evaluate", observed_evaluation)
    refresh("scheduled", run_kind="scheduled_refresh")
    with pytest.raises(ValueError, match="different plan"):
        refresh("scheduled", step=8, run_kind="scheduled_refresh")
    with monkeypatch.context() as patch:
        patch.setattr(pipeline.Momentum, "lookback", 14)
        with pytest.raises(ValueError, match="different plan"):
            refresh("scheduled", run_kind="scheduled_refresh")
    with pytest.raises(ValueError, match="replace the published model roster"):
        pipeline.run(
            model_names=["naive"],
            run_id="omitted",
            verbose=False,
            run_kind="scheduled_refresh",
        )
    assert manifest("omitted")["status"] == "failed"
    assert load_forecast_data()[1]["run_id"] == "scheduled"


def test_omitted_optional_model_fails_against_requested_roster(isolated, monkeypatch):
    monkeypatch.setattr(
        pipeline,
        "_evaluation_models",
        lambda names, legacy: pipeline.get_models(["naive"]),
    )
    with pytest.raises(ValueError, match="Actual model roster"):
        pipeline.run(model_names=["ets"], run_id="missing-ets", verbose=False)
    failed = manifest("missing-ets")
    assert failed["status"] == "failed" and failed["kind"] == "new_candidate"
    assert failed["plan"]["expected_roster"] == ["naive", "ets"]
    assert not (config.ARTIFACT_DIR / "meta.json").exists()


def test_changed_input_hash_prevents_reusing_or_replaying_run(isolated):
    raw = isolated / "input.datauri.txt"
    raw.write_bytes(config.RAW_FILE.read_bytes())
    refresh("original", raw_path=raw)
    raw.write_bytes(raw.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="different plan"):
        refresh("original", raw_path=raw)
    with pytest.raises(ValueError, match="input hashes differ"):
        refresh("different-input", raw_path=raw, replay_of="original")
    assert manifest("different-input")["status"] == "failed"
    assert manifest("original")["status"] == "complete"


def test_trial_log_recovers_from_interrupted_completion(isolated, monkeypatch):
    original = pipeline.save_manifest

    def interrupt(directory: Path, details, status, **fields):
        if status == "complete":
            raise OSError("interrupted write")
        original(directory, details, status, **fields)

    with monkeypatch.context() as patch:
        patch.setattr(pipeline, "save_manifest", interrupt)
        with pytest.raises(OSError, match="interrupted write"):
            refresh("retry", run_kind="scheduled_refresh")
    assert manifest("retry")["status"] == "failed"
    assert not (config.ARTIFACT_DIR / "meta.json").exists()
    refresh("retry", run_kind="scheduled_refresh")
    assert manifest("retry")["attempt"] == 2
    assert len(pd.read_csv(config.RESULTS_DIR / "trials.csv")) == 2
    assert load_forecast_data()[1]["run_id"] == "retry"


def test_missing_model_metrics_never_reach_gate(isolated, monkeypatch):
    original = pipeline._evaluate

    def omit_model(*args, **kwargs):
        backtests, scores, calibration = original(*args, **kwargs)
        return (
            backtests,
            [score[score.model != "momentum"] for score in scores],
            calibration,
        )

    monkeypatch.setattr(pipeline, "_evaluate", omit_model)
    with pytest.raises(ValueError, match="Incomplete or unexpected comparison keys"):
        refresh("missing-metrics", run_kind="scheduled_refresh")
    assert manifest("missing-metrics")["status"] == "failed"
    assert not (config.ARTIFACT_DIR / "forecast_page.json").exists()


def test_interrupted_publication_fails_closed_then_recovers(isolated, monkeypatch):
    refresh("old", run_kind="scheduled_refresh")
    original = pipeline.shutil.copyfile

    def interrupt(source, target):
        if source.name == "meta.json":
            raise OSError("metadata publish interrupted")
        original(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(pipeline.shutil, "copyfile", interrupt)
        with pytest.raises(OSError, match="metadata publish interrupted"):
            refresh("new", run_kind="scheduled_refresh")
    assert manifest("new")["status"] == "complete"
    with pytest.raises(ValueError, match="publication is incomplete"):
        load_forecast_data()
    refresh("new", run_kind="scheduled_refresh")
    assert load_forecast_data()[1]["run_id"] == "new"
    assert len(pd.read_csv(config.RESULTS_DIR / "trials.csv")) == 4


def test_historical_bundle_roster_is_preserved_on_refresh(isolated):
    config.ARTIFACT_DIR.mkdir()
    old = {
        "data_through": "2026-12-13",
        "forecast": [{"model": name} for name in ("naive", "momentum", "ets")],
    }
    path = config.ARTIFACT_DIR / "forecast_page.json"
    path.write_text(json.dumps(old))
    with pytest.raises(ValueError, match="replace the published model roster"):
        refresh("smaller", run_kind="scheduled_refresh")
    assert manifest("smaller")["status"] == "failed"
    assert json.loads(path.read_text()) == old
