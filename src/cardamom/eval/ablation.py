"""Run the frozen E1 arrivals ablation offline and archive research results."""

import argparse
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

import numpy as np
import pandas as pd

from .. import config, pipeline
from ..data import clean_auctions, weekly_series
from ..data.clean import load_raw
from ..data.schema import CLEAN_AUCTIONS, RAW_AUCTIONS, WEEKLY_SERIES
from ..features.arrivals import ARRIVALS_FEATURE, ARRIVALS_WINDOWS, arrivals_features
from ..models import get_models
from ..models.ml import MIN_REGRESSION_CASES, FeatureGroupRegression
from .gate import promotion_gate
from .manifest import (
    WEEKLY_ISSUE,
    comparison_plan,
    digest,
    input_hashes,
    validate_evaluation,
)
from .metrics import metrics
from .results import run_directory, run_lock, save_manifest, write_results

CASES = ["window", "origin", "target_week", "h"]
SCORE_KEYS = ["window", "h"]
REPORT_KEYS = ["run_id", "group", *SCORE_KEYS]
OUTCOME = ["actual_change", "last_logp"]
DIAGNOSTICS = ["training_n", "training_feature_n", "fallback"]


def match_cases(cases, roster):
    """Return finite point forecasts on exactly the common outcomes."""
    if cases.duplicated([*CASES, "model"]).any() or not cases.model.isin(roster).all():
        raise ValueError("Duplicate or unexpected ablation cases")
    agreement = cases.groupby(CASES)[OUTCOME].nunique(dropna=False)
    if agreement.gt(1).any().any():
        raise ValueError("Ablation arms disagree on actuals or origin prices")
    scored = cases.loc[np.isfinite(cases[["pred_change", *OUTCOME]]).all(axis=1)]
    common = scored.groupby(CASES)["model"].transform("size").eq(len(roster))
    return scored.loc[common]


def group_summary(full_scores, paired_scores, statuses, plan, integrity_error=None):
    """Use paired skill for research and only complete official scores for the gate."""
    _, parent, challenger = plan["expected_roster"]
    grid = pd.MultiIndex.from_product(
        [plan["windows"], range(1, plan["horizon"] + 1)], names=SCORE_KEYS
    )
    report = pd.DataFrame(index=grid)
    fields = [
        "skill_vs_naive",
        "dm_n",
        "dm_stat",
        "dm_pvalue",
        "pinball_q10",
        "pinball_q50",
        "pinball_q90",
        "interval_n",
        "coverage_80",
    ]
    for model, arm, prefix in (
        ("naive", "naive", "naive_"),
        (parent, "parent", "parent_"),
        (challenger, "challenger", ""),
    ):
        full = full_scores.loc[full_scores.model.eq(model)].set_index(SCORE_KEYS)
        paired = paired_scores.loc[paired_scores.model.eq(model)].set_index(SCORE_KEYS)
        report[f"{arm}_full_n"] = full["n"].reindex(grid, fill_value=0)
        report[f"{arm}_excluded_n"] = report[f"{arm}_full_n"] - paired["n"].reindex(
            grid, fill_value=0
        )
        report = report.join(paired[fields].add_prefix(prefix))

    report["paired_n"] = paired["n"].reindex(grid, fill_value=0)
    report["delta_vs_parent"] = (
        report["skill_vs_naive"] - report["parent_skill_vs_naive"]
    )
    focus = report.xs(plan["research_focus_weeks"], level="h")["delta_vs_parent"]
    if integrity_error or not np.isfinite(focus).all():
        decision, reason = (
            "defer",
            integrity_error or "Missing finite focus-horizon delta",
        )
    elif focus.gt(0).all():
        decision, reason = (
            "keep_for_research",
            "Positive focus-horizon delta in both windows",
        )
    else:
        decision, reason = (
            "drop",
            "Focus-horizon delta is nonpositive in at least one window",
        )

    report = report.reset_index().assign(decision=decision, reason=reason)
    if integrity_error:
        return report.assign(gate="INELIGIBLE", gate_reason=integrity_error)
    official = statuses.loc[statuses.model.eq(challenger)].set_index("h")
    gate = report.h.map(official.status)
    windows = list(plan["windows"])
    positive = official[[f"skill_vs_naive_{w}" for w in windows]].gt(0).all(axis=1)
    coverage = official[[f"coverage_80_{w}" for w in windows]]
    calibrated = (coverage.ge(0.75) & coverage.le(0.85)).all(axis=1)
    reasons = pd.Series(
        np.select(
            [positive & calibrated, ~positive & ~calibrated, ~positive],
            [
                "Both windows qualify",
                "Skill and coverage requirements unmet",
                "Skill requirement unmet",
            ],
            default="Coverage requirement unmet",
        ),
        index=official.index,
    )
    return report.assign(gate=gate, gate_reason=report.h.map(reasons))


def _with_windows(frames):
    return pd.concat(
        [frame.assign(window=window) for window, frame in frames.items()],
        ignore_index=True,
    )


def _fallback_counts(audit, prefix):
    summary = (
        audit.assign(
            forecast_n=1,
            fallback_n=audit.fallback.ne(""),
            missing_feature_n=audit.fallback.eq("missing_feature"),
            insufficient_training_n=audit.fallback.eq("insufficient_training"),
        )
        .groupby(SCORE_KEYS)[
            [
                "forecast_n",
                "fallback_n",
                "missing_feature_n",
                "insufficient_training_n",
                *DIAGNOSTICS[:2],
            ]
        ]
        .sum()
    )
    summary["fallback_rate"] = summary.fallback_n / summary.forecast_n
    return summary.add_prefix(prefix)


def compare_group(weekly, models, plan):
    """Evaluate the three frozen arms using the pipeline's split-calibrated backtest."""
    backtests, scores, calibrations = pipeline._evaluate(
        weekly, models, plan["step"], False, False
    )
    full_scores = pd.concat(scores, ignore_index=True)
    roster = plan["expected_roster"]
    challenger = models[-1]
    test = _with_windows(backtests)
    calibration = _with_windows(calibrations)
    paired = match_cases(test, roster)
    match_cases(calibration, roster)
    integrity_error = None
    try:
        validate_evaluation(plan, weekly, backtests, full_scores, calibrations)
    except ValueError as error:
        integrity_error = str(error)

    if len(paired) == len(test):
        paired_scores = full_scores
    else:
        paired_scores = pd.concat(
            [
                full_scores.iloc[:0],
                *(
                    metrics(cases, weekly=weekly, legacy=False).assign(window=window)
                    for window, cases in paired.groupby("window")
                ),
            ],
            ignore_index=True,
        )
    statuses = promotion_gate(full_scores) if not integrity_error else None
    report = group_summary(full_scores, paired_scores, statuses, plan, integrity_error)
    audit_frames = {}
    for phase, cases in (
        ("test", test),
        ("paired", paired),
        ("calibration", calibration),
    ):
        audit = challenger.case_diagnostics(cases.loc[cases.model.eq(challenger.name)])
        audit_frames[phase] = audit
        report = report.join(_fallback_counts(audit, f"{phase}_"), on=SCORE_KEYS)
    fallback_cases = pd.concat(
        [
            audit.loc[audit.fallback.ne(""), [*CASES, *DIAGNOSTICS]].assign(phase=phase)
            for phase, audit in audit_frames.items()
            if phase != "paired"
        ],
        ignore_index=True,
    )
    if statuses is not None:
        full_scores = full_scores.merge(
            statuses[["model", "h", "status"]], on=["model", "h"]
        )
    else:
        full_scores = full_scores.assign(status="INELIGIBLE")
    return report, full_scores, fallback_cases


def append_ablation(results_dir, rows):
    """Atomically append distinct run/group/horizon/window rows, preserving prior bytes."""
    output = results_dir / "ablation.csv"
    if rows.duplicated(REPORT_KEYS).any():
        raise ValueError("Duplicate ablation report keys")
    with run_lock(results_dir):
        previous = output.read_text() if output.exists() else ""
        if previous:
            existing = pd.read_csv(output, dtype={"run_id": str, "group": str})
            if list(existing.columns) != list(rows.columns):
                raise ValueError("Incompatible ablation report columns")
            if not existing.merge(rows[REPORT_KEYS], on=REPORT_KEYS).empty:
                raise ValueError("Ablation report already contains these keys")
        with NamedTemporaryFile(mode="w", dir=results_dir, delete=False) as scratch:
            staged = Path(scratch.name)
            try:
                scratch.write(previous)
                if previous and not previous.endswith("\n"):
                    scratch.write("\n")
                rows.to_csv(scratch, header=not previous, index=False)
                scratch.close()
                staged.replace(output)
            finally:
                staged.unlink(missing_ok=True)


def run(results_dir):
    started = time.monotonic()
    run_id = uuid4().hex
    directory = run_directory(results_dir, run_id)
    naive, parent = get_models(["naive", "ridge"])
    challenger = FeatureGroupRegression("ridge_arrivals", parent, arrivals_features)
    models = [naive, parent, challenger]
    roster = [model.name for model in models]
    raw_path = config.RAW_FILE
    plan = comparison_plan(raw_path, models, roster, config.BACKTEST_STEP, False)
    plan.update(
        phase="E1",
        group="arrivals",
        selection="One predeclared group, fixed existing Ridge alpha=30. No data-driven selection.",
        stop_rule="Score both windows once, then stop after this group.",
        added_feature={
            "name": ARRIVALS_FEATURE,
            "version": 1,
            "formula": "log(mean arrived over trailing 4 weeks) - log(mean arrived over trailing 26 weeks)",
            "windows": [{"weeks": w, "min_valid": n} for w, n in ARRIVALS_WINDOWS],
            "valid": "Observed, completed Sunday weeks with finite positive qty_arrived. Each calendar window includes the origin.",
            "training": "Exactly the same rows and labels as the parent. Use raw zero log ratio for unavailable added feature before scaling. Training counts in the report sum eligible row exposures over the indicated forecasts.",
            "issuance": "If below the minimum training count, both Ridge arms use naive. Otherwise on missing added feature use the parent's exact prediction. Retain fallbacks in test and calibration.",
            "min_regression_cases": MIN_REGRESSION_CASES,
        },
        research_decision="Keep only for research if paired skill increases at four weeks in both windows. Defer invalid comparisons. Gate uses complete official cases only.",
    )
    manifest = {
        "version": 1,
        "weekly_issue": WEEKLY_ISSUE,
        "run_id": run_id,
        "kind": "new_candidate",
        "replay_of": None,
        "as_of": pipeline._now(),
        "attempt": 1,
        "plan": plan,
    }
    with run_lock(directory):
        save_manifest(directory, manifest, "planned")
        try:
            raw = RAW_AUCTIONS.validate(load_raw(raw_path))
            clean = CLEAN_AUCTIONS.validate(clean_auctions(raw))
            weekly = WEEKLY_SERIES.validate(weekly_series(clean))
            report, scores, fallbacks = compare_group(weekly, models, plan)
            if input_hashes(raw_path, models) != plan["inputs"]:
                raise ValueError("Auction inputs changed during evaluation")
            through = str(weekly.index[-1].date())
            report = report.assign(
                run_id=run_id, group=plan["group"], data_through=through
            )
            report = report[
                [*REPORT_KEYS, *report.columns.difference(REPORT_KEYS, sort=False)]
            ]
            generated_at = pipeline._now()
            write_results(
                results_dir,
                scores,
                roster,
                {**plan, "data_through": through},
                generated_at,
                manifest=manifest,
                model_parameters=plan["model_parameters"],
            )
            fallback_path = directory / "fallbacks.csv"
            fallbacks.to_csv(fallback_path, index=False)
            append_ablation(results_dir, report)
            save_manifest(
                directory,
                manifest,
                "complete",
                data_through=through,
                generated_at=generated_at,
                decision=report.decision.iloc[0],
                reason=report.reason.iloc[0],
                fallback_sha256=digest(fallback_path),
                metrics_sha256=digest(results_dir / "metrics" / f"{run_id}.csv"),
            )
        except Exception as error:
            save_manifest(
                directory, manifest, "failed", error=f"{type(error).__name__}: {error}"
            )
            raise

    focus = report.loc[report.h.eq(plan["research_focus_weeks"])]
    shown = [
        "window",
        "paired_n",
        "skill_vs_naive",
        "parent_skill_vs_naive",
        "delta_vs_parent",
        "test_fallback_n",
        "calibration_fallback_n",
        "gate",
        "decision",
    ]
    print(
        f"{run_id}: {len(weekly)} weeks through {through}, {len(report)} ablation rows, {len(scores)} metrics rows in {time.monotonic() - started:.2f}s"
    )
    print(focus[shown].to_string(index=False, float_format=lambda x: f"{x:.9f}"))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR)
    run(parser.parse_args().results_dir)
