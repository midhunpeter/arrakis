#!/usr/bin/env python3
"""Run prompts from the docs/CODEX_PROMPTS*.md files one at a time, with gates, a direction review and approval.

    uv run python tools/agent/run_prompts.py list
    uv run python tools/agent/run_prompts.py status
    uv run python tools/agent/run_prompts.py mark-done P0 P1 P5
    uv run python tools/agent/run_prompts.py run A1 --dry-run
    uv run python tools/agent/run_prompts.py run --next          # next unapproved step in the configured sequence
    uv run python tools/agent/run_prompts.py run --from A1 --to A2
    uv run python tools/agent/run_prompts.py run E3 --force      # repeat a step (e.g. one more external group)

See tools/agent/README.md.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402
import review  # noqa: E402
from prompts import PromptSpec, parse_prompts, parse_standing  # noqa: E402

HERE = Path(__file__).resolve().parent
PREAMBLE = """This task is run by an automated harness, one prompt at a time.
Follow AGENTS.md and the standing instructions below. Do only what the task asks; do not widen scope.
Do not edit these protected paths: {protected}.
Do not create or switch git branches and do not commit; the harness commits.
Finish with a short report: what you changed, the exact commands you ran, and their real outputs
(copy numbers from tool output, never from memory).
{standing}
TASK
"""


# ---------------------------------------------------------------- helpers
def git(args, cwd, check=True) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout.strip()


def run_streaming(cmd, stdin_text, cwd, log_path, timeout) -> tuple[int, str]:
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    tail: list[str] = []
    with open(log_path, "w") as log:
        p = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=cwd,
        )
        timer = threading.Timer(timeout, p.kill)
        timer.start()
        try:
            try:
                p.stdin.write(stdin_text)
                p.stdin.close()
            except BrokenPipeError:
                pass
            for line in p.stdout:
                print(line, end="")
                log.write(line)
                tail.append(line)
                tail = tail[-200:]
            p.wait()
        finally:
            timer.cancel()
    return p.returncode, "".join(tail)


def section(md: str, nums: list[str]) -> str:
    out = []
    for n in nums:
        m = re.search(rf"^## {re.escape(n)}\..*?(?=^## |\Z)", md, re.M | re.S)
        if m:
            out.append(m.group(0).strip())
    return "\n\n".join(out)


def build_plan_excerpt(repo: Path, S: dict) -> str:
    """Concatenate the configured plan excerpts (whole file or numbered sections, capped in size)."""
    default = [
        {
            "file": S.get("plan_file", "docs/PLAN.md"),
            "sections": ["3", "5", "6"],
            "max_chars": 8000,
        }
    ]
    parts = []
    for ex in S.get("plan_excerpts") or default:
        f = repo / ex["file"]
        if not f.exists():
            parts.append(f"### {ex['file']}\n(file not found)")
            continue
        md = f.read_text(errors="replace")
        txt = (section(md, ex["sections"]) if ex.get("sections") else "") or md
        lim = ex.get("max_chars", 8000)
        if len(txt) > lim:
            txt = txt[:lim] + "\n[... truncated ...]"
        parts.append(f"### {ex['file']}\n{txt}")
    return "\n\n".join(parts)


def expand_tmp(cmd: str) -> str:
    """`{tmp}` in a gate command becomes a fresh temporary directory (keeps official outputs untouched)."""
    return (
        cmd.replace("{tmp}", tempfile.mkdtemp(prefix="agent_gate_"))
        if "{tmp}" in cmd
        else cmd
    )


@dataclass
class Ctx:
    repo: Path
    settings: dict
    manifest: dict
    specs: dict
    standing: str = ""
    run_agent: callable = None  # (prompt_text, run_dir, label) -> (rc, final_message)
    run_review: callable = None  # (prompt_text, run_dir) -> text
    review_enabled: bool = False
    ask: callable = input
    auto_approve: bool = False
    assume_yes: bool = False
    dry_run: bool = False
    force: bool = False
    max_fix: int | None = None
    state_path: Path = None
    state: dict = field(default_factory=dict)

    def __post_init__(self):
        self.state_path = self.state_path or self.repo / ".agent" / "state.json"
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text())

    def save(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(self.state, indent=2))


def is_preset_done(ctx: Ctx, pid: str) -> bool:
    """Steps listed in plan.toml `preset_done` were completed by hand before the harness was installed."""
    return pid in ctx.settings.get("preset_done", [])


def is_done(ctx: Ctx, pid: str) -> bool:
    e = ctx.state.get(pid, {})
    return (
        e.get("status") == "approved"
        or e.get("approved_runs", 0) > 0
        or is_preset_done(ctx, pid)
    )


def set_state(ctx: Ctx, pid: str, **fields):
    """Update a prompt's state. A new run archives the previous outcome in `history`; approvals are counted so a
    step that was approved once stays 'done' for dependency purposes even if a later repeat is rejected."""
    prev = ctx.state.get(pid, {})
    hist = list(prev.get("history", []))
    status = fields.get("status")
    if status == "running" and prev:
        hist.append({k: prev.get(k) for k in ("status", "branch", "updated")})
    entry = {"updated": time.strftime("%F %T"), **fields}
    entry["history"] = hist
    entry["runs"] = prev.get("runs", 0) + (1 if status == "running" else 0)
    entry["approved_runs"] = prev.get("approved_runs", 0) + (
        1 if status == "approved" else 0
    )
    ctx.state[pid] = entry
    ctx.save()


def default_runners(settings, repo: Path):
    def fill(tpl, last):
        return [c.replace("{last_message_file}", str(last)) for c in tpl]

    def run_agent(text, run_dir, label):
        last = Path(run_dir) / f"{label}_last_message.md"
        rc, tail = run_streaming(
            fill(settings["agent_cmd"], last),
            text,
            repo,
            Path(run_dir) / f"{label}.log",
            settings.get("agent_timeout", 3600),
        )
        return rc, (last.read_text() if last.exists() else tail[-4000:])

    def run_review(text, run_dir):
        tpl = settings.get("reviewer_cmd") or []
        if not tpl:
            return ""
        last = Path(run_dir) / "review_last_message.md"
        rc, tail = run_streaming(
            fill(tpl, last),
            text,
            repo,
            Path(run_dir) / "review.log",
            settings.get("review_timeout", 900),
        )
        return last.read_text() if last.exists() else tail

    return run_agent, run_review


def preamble(ctx: Ctx) -> str:
    standing = (
        f"\nSTANDING INSTRUCTIONS (from the prompts file)\n{ctx.standing}\n"
        if ctx.standing
        else ""
    )
    return PREAMBLE.format(
        protected=", ".join(ctx.settings["protected"]), standing=standing
    )


# ---------------------------------------------------------------- core flow
def dirty(repo: Path) -> list[str]:
    out = git(["status", "--porcelain"], repo)
    return [ln for ln in out.splitlines() if ln and not ln[3:].startswith(".agent")]


def run_prompt(pid: str, ctx: Ctx) -> str:
    spec: PromptSpec = ctx.specs[pid]
    mf = ctx.manifest.get(pid, {})
    S = ctx.settings
    repo = ctx.repo
    if is_done(ctx, pid) and not ctx.force:
        why = (
            "marked done in plan.toml (preset_done)"
            if is_preset_done(ctx, pid) and pid not in ctx.state
            else "already approved"
        )
        print(f"{pid}: {why}, skipping (use --force to repeat it)")
        return "approved"

    for dep in mf.get("depends_on", []):
        if not is_done(ctx, dep):
            print(
                f"{pid}: BLOCKED, depends on {dep} which is not approved (use mark-done if you did it by hand)"
            )
            return "blocked"

    failed_pre = []
    for cmd in mf.get("prerequisites", []):
        rc, out = checks.run_shell(cmd, repo, 300)
        if rc != 0:
            failed_pre.append((cmd, out.strip()[-300:]))
    if failed_pre:
        print(f"\n{pid}: BLOCKED. This prompt needs something from you first.\n")
        print(spec.before or "(no instructions written in the prompts file)")
        print("\nFailed prerequisite checks:")
        for c, o in failed_pre:
            print(f"  $ {c}\n    {o}")
        if mf.get("prereq_hint"):
            print("\n" + mf["prereq_hint"])
        if not ctx.dry_run and not is_done(ctx, pid):
            set_state(ctx, pid, status="blocked")
        return "blocked"

    allow = mf.get("allow", S["default_allow"])
    gates = ([] if mf.get("skip_base_gates") else list(S["base_gates"])) + list(
        mf.get("gates", [])
    )
    if ctx.dry_run:
        print(
            f"\n=== DRY RUN {pid}: {spec.title}  (from {spec.source or 'prompts file'})"
        )
        print(
            f"needs_you={spec.needs_you}  human_required={mf.get('human_required', True)}"
        )
        print(f"depends on    : {mf.get('depends_on', [])}")
        print(f"confirm       : {mf.get('confirm', '(none)')}")
        print(
            f"allowed paths : {allow}\nprotected     : {S['protected']} (except {mf.get('allow_protected', [])})"
        )
        print(f"gates         : {gates}\nbaseline check: {bool(mf.get('baseline'))}")
        print(
            f"expect files  : {mf.get('expect_files', [])}\nprompt chars  : {len(spec.text)}"
        )
        return "dry-run"

    if mf.get("confirm") and not ctx.assume_yes:
        ans = ctx.ask(f"\n{pid}: {mf['confirm']}\nProceed? [y/N]: ").strip().lower()[:1]
        if ans != "y":
            print(f"{pid}: not confirmed; nothing was run.")
            return "blocked"

    if dirty(repo):
        print(
            "Working tree has uncommitted changes. Commit or stash them first:\n"
            + "\n".join(dirty(repo))
        )
        return "error"

    run_dir = repo / ".agent" / "runs" / pid
    run_dir.mkdir(parents=True, exist_ok=True)
    base_branch = git(["rev-parse", "--abbrev-ref", "HEAD"], repo)
    base_sha = git(["rev-parse", "HEAD"], repo)
    branch = f"agent/{pid}"
    if git(["branch", "--list", branch], repo):
        branch = f"agent/{pid}-{int(time.time())}"
    git(["checkout", "-b", branch], repo)
    set_state(ctx, pid, status="running", branch=branch, base=base_sha)

    max_fix = S.get("max_fix_attempts", 1) if ctx.max_fix is None else ctx.max_fix
    feedback, attempts, human_rounds = "", 0, 0
    verdict: dict = {}
    while True:
        # ---- agent attempt
        label = f"agent{attempts}"
        text = (
            preamble(ctx)
            + spec.text
            + (
                f"\n\nFEEDBACK ON THE PREVIOUS ATTEMPT (fix only this):\n{feedback}"
                if feedback
                else ""
            )
        )
        rc, final_msg = ctx.run_agent(text, run_dir, label)
        git(["add", "-A"], repo)
        if git(["diff", "--cached", "--name-only"], repo):
            git(
                [
                    "-c",
                    "user.name=agent-harness",
                    "-c",
                    "user.email=agent@local",
                    "commit",
                    "-q",
                    "-m",
                    f"agent({pid}) attempt {attempts}",
                ],
                repo,
            )
        changed = [
            f
            for f in git(["diff", "--name-only", base_sha, "HEAD"], repo).splitlines()
            if f
        ]

        # ---- deterministic checks
        results: list[tuple[str, bool, str]] = []
        if rc != 0:
            results.append(("agent process exit code", False, f"exit {rc}"))
        for g in gates:
            r, out = checks.run_shell(expand_tmp(g), repo)
            results.append((g, r == 0, "ok" if r == 0 else out.strip()[-500:]))
        if mf.get("baseline"):
            r, out = checks.run_shell(expand_tmp(S["baseline_cmd"]), repo)
            results.append(
                (S["baseline_cmd"], r == 0, "ok" if r == 0 else out.strip()[-500:])
            )
            results += checks.baseline_check(S["baseline_pairs"], repo)
        miss = checks.missing_files(mf.get("expect_files", []), repo)
        if miss:
            results.append(
                ("expected files exist", False, "missing: " + ", ".join(miss))
            )
        scope = checks.scope_issues(
            changed, allow, S["protected"], mf.get("allow_protected", [])
        )
        passed = all(ok for _, ok, _ in results) and not scope

        if not passed and attempts < max_fix:
            attempts += 1
            feedback = (
                "Automated checks failed:\n"
                + "\n".join(f"- {n}: {w}" for n, ok, w in results if not ok)
                + "".join(f"\n- SCOPE: {s}" for s in scope)
                + "\nRevert out-of-scope or protected-file changes and fix the failures without widening scope."
            )
            print(f"\n{pid}: checks failed, fix attempt {attempts}/{max_fix}")
            continue

        # ---- direction review
        diff_stat = git(["diff", "--stat", base_sha, "HEAD"], repo) or "(no changes)"
        diff = git(["diff", base_sha, "HEAD", "--", ".", ":(exclude)uv.lock"], repo)
        charter = (HERE / "charter.md").read_text()
        evidence = []
        for g in mf.get("evidence", []):
            files = sorted(repo.glob(g), key=lambda p: p.stat().st_mtime, reverse=True)[
                :1
            ]
            for f in files:
                lines = f.read_text(errors="replace").splitlines()
                shown = (
                    lines if len(lines) <= 50 else lines[:40] + ["..."] + lines[-10:]
                )
                evidence.append((str(f.relative_to(repo)), "\n".join(shown)))
        history = [
            {"id": k, **v.get("verdict", {})}
            for k, v in ctx.state.items()
            if is_done(ctx, k)
        ][-5:]
        if ctx.review_enabled:
            rp = review.build_review_prompt(
                charter=charter,
                plan_excerpt=build_plan_excerpt(repo, S),
                spec=spec,
                note=mf.get("note", ""),
                gates=results,
                scope=scope,
                diff_stat=diff_stat,
                diff=diff,
                agent_message=final_msg,
                evidence=evidence,
                history=history,
                diff_limit=S.get("diff_char_limit", 60000),
                standing=ctx.standing,
            )
            verdict = review.parse_verdict(ctx.run_review(rp, run_dir))
        else:
            verdict = {
                "on_track": "unknown",
                "recommendation": "stop",
                "skipped": True,
                "plan_adjustments": [],
                "rule_violations": [],
            }

        report = render_report(
            pid,
            spec,
            results,
            scope,
            verdict,
            diff_stat,
            final_msg,
            run_dir / f"{label}_last_message.md",
        )
        (run_dir / "report.md").write_text(report)
        print("\n" + report)

        high = [
            v
            for v in verdict.get("rule_violations", [])
            if isinstance(v, dict) and v.get("severity") == "high"
        ]
        clean = (
            passed
            and verdict.get("on_track") == "yes"
            and verdict.get("recommendation") == "continue"
            and not high
        )
        auto = ctx.auto_approve and clean and not mf.get("human_required", True)
        if auto:
            choice = "a"
            print(
                f"{pid}: auto-approved (all checks clean, reviewer on track, prompt not human-required)"
            )
        else:
            menu = (
                "[a]pprove / [r]eject / [f]eedback"
                if clean
                else "checks or review raised concerns: [r]eject (default) / [f]eedback / [a]pprove anyway"
            )
            choice = ctx.ask(f"\n{pid} decision? {menu}: ").strip().lower()[:1]
        if choice == "f" and human_rounds < 3:
            human_rounds += 1
            feedback = ctx.ask("Feedback for the agent (one line): ").strip()
            attempts += 1
            continue
        if choice == "a":
            git(["checkout", base_branch], repo)
            git(["merge", "--ff-only", branch], repo)
            set_state(
                ctx,
                pid,
                status="approved",
                branch=branch,
                base=base_sha,
                verdict=slim(verdict),
            )
            return "approved"
        git(["checkout", base_branch], repo)
        set_state(
            ctx,
            pid,
            status="rejected",
            branch=branch,
            base=base_sha,
            verdict=slim(verdict),
        )
        print(
            f"{pid}: rejected. Work kept on branch {branch}; base branch {base_branch} is untouched."
        )
        return "rejected"


def slim(v: dict) -> dict:
    return {
        k: v.get(k)
        for k in ("on_track", "recommendation", "plan_adjustments")
        if k in v
    }


def render_report(
    pid, spec, results, scope, verdict, diff_stat, final_msg, msg_path=None
) -> str:
    L = [f"# {pid}: {spec.title}", "", "## Automated checks"]
    L += [
        f"- [{'PASS' if ok else 'FAIL'}] `{n}` {'' if ok else '— ' + w[:300]}"
        for n, ok, w in results
    ] or ["- (none)"]
    L += [f"- [FAIL] scope: {s}" for s in scope]
    L += [
        "",
        "## Direction review",
        f"- on track: **{verdict.get('on_track')}**, recommendation: **{verdict.get('recommendation')}**"
        + (
            " (reviewer output could not be parsed or was skipped)"
            if verdict.get("parse_error") or verdict.get("skipped")
            else ""
        ),
    ]
    if verdict.get("did_what_was_asked"):
        L.append(f"- asked vs done: {verdict['did_what_was_asked']}")
    for v in verdict.get("rule_violations", []):
        L.append(
            f"- VIOLATION [{v.get('severity')}] {v.get('rule')}: {v.get('evidence')}"
            if isinstance(v, dict)
            else f"- VIOLATION {v}"
        )
    for s in verdict.get("scope_creep", []) or []:
        L.append(f"- scope creep: {s}")
    for c in verdict.get("claims_vs_evidence", []) or []:
        if isinstance(c, dict) and c.get("supported") != "yes":
            L.append(f"- claim not verified ({c.get('supported')}): {c.get('claim')}")
    for r in verdict.get("leakage_or_eval_integrity_risks", []) or []:
        L.append(f"- integrity risk: {r}")
    if verdict.get("plan_alignment"):
        L.append(f"- plan alignment: {verdict['plan_alignment']}")
    for a in verdict.get("plan_adjustments", []) or []:
        L.append(f"- PLAN ADJUSTMENT: {a}")
    where = f" (full text: {msg_path})" if msg_path else ""
    L += [
        "",
        "## Files changed",
        "```",
        diff_stat,
        "```",
        "",
        f"## Agent's own report (unverified){where}",
        (final_msg or "")[-3000:],
    ]
    return "\n".join(L)


# ---------------------------------------------------------------- loading and CLI
def load_specs(repo: Path, settings: dict) -> tuple[dict, str]:
    """Merge prompt files in order (later files override earlier ones with the same id), drop superseded ids."""
    files = settings.get("prompts_files") or [settings["prompts_file"]]
    specs: dict[str, PromptSpec] = {}
    standing = ""
    for rel in files:
        f = repo / rel
        if not f.exists():
            print(f"NOTE: prompts file not found, skipping: {rel}")
            continue
        md = f.read_text()
        for pid, s in parse_prompts(md, rel).items():
            specs[pid] = s
        standing = (
            parse_standing(
                md, settings.get("standing_section", "Standing instructions")
            )
            or standing
        )
    if not specs:
        sys.exit("No prompts found. Check prompts_files in tools/agent/plan.toml.")
    for pid in settings.get("superseded", {}):
        specs.pop(pid, None)
    return specs, standing


def ordered_ids(specs: dict, settings: dict) -> list[str]:
    seq = [i for i in settings.get("sequence", []) if i in specs]
    return seq + [i for i in specs if i not in seq]


def load(repo: Path, args):
    cfg = tomllib.loads((HERE / "plan.toml").read_text())
    settings, manifest = cfg["settings"], cfg.get("prompts", {})
    if getattr(args, "agent_cmd", None):
        settings["agent_cmd"] = shlex.split(args.agent_cmd)
    if getattr(args, "reviewer_cmd", None) is not None:
        settings["reviewer_cmd"] = shlex.split(args.reviewer_cmd)
    if getattr(args, "no_review", False):
        settings["reviewer_cmd"] = []
    if getattr(args, "base_gate", None):
        settings["base_gates"] = list(args.base_gate)
    specs, standing = load_specs(repo, settings)
    unknown = [i for i in settings.get("preset_done", []) if i not in specs]
    if unknown:
        print(f"NOTE: preset_done lists unknown prompt ids (ignored): {unknown}")
    return settings, manifest, specs, standing


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--repo", default=str(HERE.parents[1]))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("status")
    sh = sub.add_parser("show")
    sh.add_argument("id")
    md = sub.add_parser("mark-done")
    md.add_argument("ids", nargs="+")
    r = sub.add_parser("run")
    r.add_argument("ids", nargs="*")
    r.add_argument(
        "--next",
        action="store_true",
        help="run the next unapproved step of the configured sequence",
    )
    r.add_argument("--from", dest="frm")
    r.add_argument("--to")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--auto-approve", action="store_true")
    r.add_argument(
        "--assume-yes",
        action="store_true",
        help="skip the per-prompt 'confirm' questions",
    )
    r.add_argument(
        "--force", action="store_true", help="repeat a step that is already approved"
    )
    r.add_argument("--no-review", action="store_true")
    r.add_argument("--agent-cmd")
    r.add_argument("--reviewer-cmd")
    r.add_argument(
        "--base-gate",
        action="append",
        help="replace the base gates (repeatable); mainly for testing",
    )
    r.add_argument("--max-fix", type=int)
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    settings, manifest, specs, standing = load(repo, args)
    ctx = Ctx(
        repo=repo, settings=settings, manifest=manifest, specs=specs, standing=standing
    )
    order = ordered_ids(specs, settings)
    sup = settings.get("superseded", {})

    if args.cmd == "list":
        for pid in order:
            s = specs[pid]
            mark = " (done: preset)" if is_preset_done(ctx, pid) else ""
            print(
                f"{pid:5} {'[needs you] ' if s.needs_you else '            '}{s.title}   <{s.source}>{mark}"
            )
        for pid, by in sup.items():
            print(f"{pid:5} (superseded by {by}; hidden)")
    elif args.cmd == "status":
        for pid in order:
            e = ctx.state.get(pid, {})
            v = e.get("verdict", {})
            extra = (
                f"runs={e.get('runs', 0)} approved={e.get('approved_runs', 0)}"
                if e.get("runs")
                else ""
            )
            label = e.get("status") or (
                "done(preset)" if is_preset_done(ctx, pid) else "todo"
            )
            if not e and is_preset_done(ctx, pid):
                label = "done(preset)"
            print(
                f"{pid:5} {label:12} {e.get('updated', ''):20} {extra} "
                f"{('on_track=' + str(v.get('on_track'))) if v else ''}"
            )
    elif args.cmd == "show":
        if args.id in sup:
            sys.exit(f"{args.id} is superseded by {sup[args.id]}")
        s = specs[args.id]
        print(
            f"# {s.id}: {s.title}  <{s.source}>\n\nBEFORE:\n{s.before}\n\nPROMPT:\n{s.text}"
        )
    elif args.cmd == "mark-done":
        for pid in args.ids:
            if pid not in specs and pid not in sup:
                sys.exit(f"unknown prompt {pid}")
            prev = ctx.state.get(pid, {})
            ctx.state[pid] = {
                "status": "approved",
                "marked_by_hand": True,
                "updated": time.strftime("%F %T"),
                "runs": prev.get("runs", 0),
                "approved_runs": prev.get("approved_runs", 0) + 1,
                "history": prev.get("history", []),
            }
        ctx.save()
        print("marked:", ", ".join(args.ids))
    else:
        ids = list(args.ids)
        if args.next:
            nxt = next(
                (
                    p
                    for p in order
                    if p in settings.get("sequence", order) and not is_done(ctx, p)
                ),
                None,
            )
            if not nxt:
                sys.exit("Nothing left in the sequence: every step is approved.")
            ids.append(nxt)
        if args.frm or args.to:
            seq = [p for p in order if p in settings.get("sequence", order)]
            a = seq.index(args.frm) if args.frm else 0
            b = seq.index(args.to) if args.to else len(seq) - 1
            ids += seq[a : b + 1]
        if not ids:
            sys.exit("give prompt ids, --next, or --from/--to")
        ctx.auto_approve, ctx.dry_run, ctx.force, ctx.max_fix = (
            args.auto_approve,
            args.dry_run,
            args.force,
            args.max_fix,
        )
        ctx.assume_yes = args.assume_yes
        ctx.run_agent, ctx.run_review = default_runners(settings, repo)
        ctx.review_enabled = bool(settings.get("reviewer_cmd"))
        if not ctx.review_enabled:
            print(
                "NOTE: no reviewer configured; every step will need your manual approval."
            )
        for pid in ids:
            if pid in sup:
                sys.exit(f"{pid} is superseded by {sup[pid]}; run those instead.")
            if pid not in specs:
                sys.exit(f"unknown prompt {pid}")
            res = run_prompt(pid, ctx)
            if res not in ("approved", "dry-run"):
                print(f"\nStopping at {pid} ({res}).")
                sys.exit(1)


if __name__ == "__main__":
    main()
