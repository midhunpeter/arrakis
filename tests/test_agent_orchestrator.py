"""Tests for tools/agent (the prompt-running harness). No Codex, no network: fake agent and reviewer."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "agent"))

import checks  # noqa: E402
import review  # noqa: E402
import run_prompts as rp  # noqa: E402
from prompts import parse_prompts, parse_standing  # noqa: E402

SAMPLE = """# Title

## P1. Do the thing

Before text.

```
prompt one body
```

## P6c. Needs setup **[needs you]**

Before this prompt:

1. install
   ```bash
   pip install x
   ```

```
prompt six c body
```

## Review prompts

### R1. Audit

```
audit body
```

## Appendix

```
not a prompt
```
"""


def sh(cwd, *a):
    return subprocess.run(
        a, cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def make_repo():
    d = Path(tempfile.mkdtemp())
    sh(d, "git", "init", "-q", "-b", "main")
    sh(d, "git", "config", "user.email", "t@t")
    sh(d, "git", "config", "user.name", "t")
    (d / "docs").mkdir()
    (d / "docs/PLAN.md").write_text("plan")
    (d / "README.md").write_text("r")
    (d / ".gitignore").write_text(".agent/\n")
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-q", "-m", "init")
    return d


SETTINGS = {
    "base_gates": [],
    "default_allow": ["src/**"],
    "protected": ["docs/PLAN.md"],
    "plan_file": "docs/PLAN.md",
    "baseline_cmd": "true",
    "baseline_pairs": [],
    "max_fix_attempts": 1,
}
GOOD = json.dumps(
    {
        "on_track": "yes",
        "recommendation": "continue",
        "plan_adjustments": [],
        "rule_violations": [],
    }
)
STOP = json.dumps(
    {
        "on_track": "no",
        "recommendation": "stop",
        "plan_adjustments": ["rethink"],
        "rule_violations": [],
    }
)


def make_ctx(repo, manifest, agent, reviewer=GOOD, answers=(), standing="", **kw):
    specs = parse_prompts(SAMPLE)
    ctx = rp.Ctx(
        repo=repo,
        settings=dict(SETTINGS),
        manifest=manifest,
        specs=specs,
        standing=standing,
        **kw,
    )
    ans = iter(answers)

    def ask(_msg):
        try:
            return next(ans)
        except StopIteration:
            raise AssertionError("ask() called more often than expected")

    ctx.ask = ask
    ctx.run_agent = lambda text, run_dir, label: agent(repo, text)
    ctx.run_review = lambda text, run_dir: (
        reviewer if isinstance(reviewer, str) else reviewer(text)
    )
    ctx.review_enabled = reviewer is not None
    return ctx


def writer(files):
    def agent(repo, text):
        for name, content in files.items():
            p = Path(repo) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        return 0, "report: did it"

    return agent


# ---- parsing and checks
def test_parse_prompts_sample():
    s = parse_prompts(SAMPLE)
    assert list(s) == ["P1", "P6c", "R1"]
    assert s["P1"].text == "prompt one body" and s["P1"].before == "Before text."
    assert s["P6c"].needs_you and s["P6c"].title == "Needs setup"
    assert s["P6c"].text == "prompt six c body" and "pip install x" in s["P6c"].before
    assert s["R1"].text == "audit body"


def _doc(name):
    for cand in (name, name.replace(".MD", ".md"), name.lower()):
        f = ROOT / "docs" / cand
        if f.exists():
            return f
    return None


def test_parse_real_original_prompts_file():
    f = _doc("CODEX_PROMPTS.md") or (
        ROOT / "docs_tmp_CODEX_PROMPTS.md"
        if (ROOT / "docs_tmp_CODEX_PROMPTS.md").exists()
        else None
    )
    if not f:
        return
    s = parse_prompts(f.read_text())
    expected = [
        "P0",
        "P1",
        "P2",
        "P3",
        "P4a",
        "P4b",
        "P4c",
        "P5",
        "P6a",
        "P6b",
        "P6c",
        "P6d",
        "P7",
        "P8",
        "P9",
        "R1",
        "R2",
        "R3",
    ]
    assert set(expected) <= set(s)
    assert all(len(v.text) > 80 for v in s.values())
    assert (
        s["P6c"].text.startswith("Make the Chronos adapter")
        and "pip install torch" in s["P6c"].before
    )


def test_parse_real_updated_prompts_file():
    f = _doc("CODEX_PROMPTS_UPDATED.MD")
    if not f:
        return
    md = f.read_text()
    s = parse_prompts(md)
    expected = [
        "A1",
        "T1",
        "A2",
        "B1",
        "S1",
        "B2",
        "E1",
        "E2",
        "E3",
        "L1",
        "D1",
        "O1",
        "O2",
        "O3",
        "R3",
    ]
    assert set(expected) <= set(s)
    assert all(
        s[i].text.startswith(
            "Follow docs/CODEX_PROMPTS_UPDATED.MD standing instructions"
        )
        for i in expected
    )
    assert "pre-2020" in parse_standing(md)


def test_manifest_is_consistent_with_settings():
    import tomllib

    cfg = tomllib.loads((ROOT / "tools" / "agent" / "plan.toml").read_text())
    S, P = cfg["settings"], cfg["prompts"]
    assert all(i in P for i in S["sequence"]), (
        "every sequence step needs a manifest entry"
    )
    assert not [i for i in S["superseded"] if i in P], (
        "superseded prompts should not keep manifest entries"
    )
    ids = set(P) | set(S["sequence"])
    assert not [
        (k, d) for k, v in P.items() for d in v.get("depends_on", []) if d not in ids
    ]
    for k, v in P.items():
        for g in v.get("allow", []) + v.get("allow_protected", []):
            assert isinstance(g, str), k
    assert (
        "docs/CODEX_PROMPTS_UPDATED.MD" in S["protected"]
        and "docs/PLAN_UPDATED_GOAL.MD" in S["protected"]
    )


def test_parse_updated_format_sample():
    md = """# Codex prompts

## Run order

1. **A1 -> T1**

## Standing instructions for each block

Rule one.
- Rule two.

## A1 \u00b7 Audit it

```text
audit prompt body
second line
```

## E2 \u00b7 Needs files **[needs you]**

Before text.

```text
e2 body
```

## Not a prompt

```text
ignored
```
"""
    s = parse_prompts(md, "f.md")
    assert list(s) == ["A1", "E2"]
    assert s["A1"].text == "audit prompt body\nsecond line" and s["A1"].source == "f.md"
    assert s["E2"].needs_you and s["E2"].before == "Before text."
    assert parse_standing(md) == "Rule one.\n- Rule two."
    assert parse_standing("# only\n") == ""


def test_text_fence_not_confused_with_code_fence():
    md = "## A1 \u00b7 T\n\n```bash\nnot the prompt\n```\n\n```text\nthe prompt\n```\n\n```python\nalso not\n```\n"
    assert parse_prompts(md)["A1"].text == "the prompt"


def test_glob_and_scope():
    assert checks.match_any("src/a/b.py", ["src/**"]) and not checks.match_any(
        "tests/x.py", ["src/**"]
    )
    assert checks.match_any("data/raw/x.txt", ["data/raw/**"]) and not checks.match_any(
        "README.md", ["data/**"]
    )
    assert checks.match_any("README.md", ["*.md"]) and not checks.match_any(
        "docs/a.md", ["*.md"]
    )
    iss = checks.scope_issues(
        ["src/a.py", "docs/PLAN.md", "other.txt", "data/raw/store/x"],
        ["src/**"],
        ["docs/PLAN.md", "data/raw/**"],
        ["data/raw/store/**"],
    )
    assert any("protected" in i and "PLAN" in i for i in iss)
    assert any("outside" in i and "other.txt" in i for i in iss)
    assert len(iss) == 2


def test_csv_equal():
    d = Path(tempfile.mkdtemp())
    (d / "a.csv").write_text("x,y\n1,2.0000000001\nfoo,3\n")
    (d / "b.csv").write_text("x,y\n1,2.0\nfoo,3\n")
    (d / "c.csv").write_text("x,y\n1,2.5\nfoo,3\n")
    assert checks.csv_equal(d / "a.csv", d / "b.csv")[0]
    ok, why = checks.csv_equal(d / "a.csv", d / "c.csv")
    assert not ok and "row 1" in why
    assert not checks.csv_equal(d / "a.csv", d / "missing.csv")[0]


def test_parse_verdict():
    assert (
        review.parse_verdict("```json\n" + GOOD + "\n```")["recommendation"]
        == "continue"
    )
    assert review.parse_verdict("sure! here: " + STOP + " done")["on_track"] == "no"
    bad = review.parse_verdict("no json here")
    assert bad["recommendation"] == "stop" and bad["parse_error"]
    odd = review.parse_verdict(
        json.dumps({"on_track": "maybe", "recommendation": "ship it"})
    )
    assert odd["on_track"] == "unknown" and odd["recommendation"] == "stop"


def test_review_prompt_contains_untrusted_warning_and_truncates():
    spec = parse_prompts(SAMPLE)["P1"]
    p = review.build_review_prompt(
        charter="C",
        plan_excerpt="P",
        spec=spec,
        note="",
        gates=[("g", True, "ok")],
        scope=[],
        diff_stat="1 file",
        diff="x" * 500,
        agent_message="m",
        evidence=[("f.csv", "a,b")],
        history=[],
        diff_limit=100,
    )
    assert (
        "untrusted" in p
        and "diff truncated" in p
        and "f.csv" in p
        and "prompt one body" in p
    )


# ---- orchestration flows
def test_happy_path_merges_after_approval():
    repo = make_repo()
    ctx = make_ctx(
        repo,
        {"P1": {"allow": ["src/**"]}},
        writer({"src/a.py": "x=1\n"}),
        answers=["a"],
    )
    assert rp.run_prompt("P1", ctx) == "approved"
    assert sh(repo, "git", "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert (repo / "src/a.py").exists()
    assert ctx.state["P1"]["status"] == "approved"
    assert "agent(P1)" in sh(repo, "git", "log", "--oneline")
    assert (repo / ".agent/runs/P1/report.md").exists()
    assert rp.run_prompt("P1", ctx) == "approved"  # second call skips


def test_scope_violation_blocks_and_reject_leaves_base_untouched():
    repo = make_repo()
    ag = writer({"docs/PLAN.md": "tampered", "src/a.py": "x"})
    ctx = make_ctx(repo, {"P1": {}}, ag, answers=["r"], max_fix=0)
    assert rp.run_prompt("P1", ctx) == "rejected"
    assert (repo / "docs/PLAN.md").read_text() == "plan"
    assert not (repo / "src/a.py").exists()
    assert sh(repo, "git", "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert "agent/P1" in sh(repo, "git", "branch")  # kept for inspection
    assert "protected path changed" in (repo / ".agent/runs/P1/report.md").read_text()


def test_failed_gate_triggers_fix_attempt_with_feedback():
    repo = make_repo()
    seen = []

    def agent(r, text):
        seen.append(text)
        (Path(r) / "src").mkdir(exist_ok=True)
        (Path(r) / "src/a.py").write_text("x")
        if "FEEDBACK" in text:
            (Path(r) / "ok.txt").write_text("ok")
        return 0, "r"

    ctx = make_ctx(
        repo,
        {"P1": {"allow": ["src/**", "ok.txt"], "gates": ["test -f ok.txt"]}},
        agent,
        answers=["a"],
    )
    assert rp.run_prompt("P1", ctx) == "approved"
    assert len(seen) == 2 and "test -f ok.txt" in seen[1]
    assert (repo / "ok.txt").exists()


def test_reviewer_stop_prevents_auto_approve():
    repo = make_repo()
    ctx = make_ctx(
        repo,
        {"P1": {"allow": ["src/**"], "human_required": False}},
        writer({"src/a.py": "x"}),
        reviewer=STOP,
        answers=["r"],
        auto_approve=True,
    )
    assert rp.run_prompt("P1", ctx) == "rejected"
    assert not (repo / "src/a.py").exists()
    assert ctx.state["P1"]["verdict"]["plan_adjustments"] == ["rethink"]


def test_auto_approve_only_when_clean_and_not_human_required():
    repo = make_repo()
    ctx = make_ctx(
        repo,
        {"P1": {"allow": ["src/**"], "human_required": False}},
        writer({"src/a.py": "x"}),
        answers=[],
        auto_approve=True,
    )  # ask() would raise if called
    assert rp.run_prompt("P1", ctx) == "approved"
    repo2 = make_repo()
    ctx2 = make_ctx(
        repo2,
        {"P1": {"allow": ["src/**"]}},
        writer({"src/a.py": "x"}),
        answers=["r"],
        auto_approve=True,
    )
    assert (
        rp.run_prompt("P1", ctx2) == "rejected"
    )  # human_required defaults to True -> asked


def test_no_reviewer_means_manual_approval_even_with_auto():
    repo = make_repo()
    ctx = make_ctx(
        repo,
        {"P1": {"allow": ["src/**"], "human_required": False}},
        writer({"src/a.py": "x"}),
        reviewer=None,
        answers=["a"],
        auto_approve=True,
    )
    assert (
        rp.run_prompt("P1", ctx) == "approved"
        and ctx.state["P1"]["verdict"]["recommendation"] == "stop"
    )


def test_blocked_by_prerequisites_creates_no_branch():
    repo = make_repo()
    ctx = make_ctx(
        repo,
        {
            "P6c": {
                "prerequisites": ["test -f nothing_here"],
                "prereq_hint": "do the setup",
            }
        },
        writer({}),
        answers=[],
    )
    assert rp.run_prompt("P6c", ctx) == "blocked"
    assert "agent/P6c" not in sh(repo, "git", "branch")
    assert ctx.state["P6c"]["status"] == "blocked"


def test_depends_on_requires_approved_or_marked_done():
    repo = make_repo()
    ctx = make_ctx(
        repo,
        {"P6c": {"depends_on": ["P1"], "allow": ["src/**"]}},
        writer({"src/a.py": "x"}),
        answers=["a"],
    )
    assert rp.run_prompt("P6c", ctx) == "blocked"
    ctx.state["P1"] = {"status": "approved"}
    assert rp.run_prompt("P6c", ctx) == "approved"


def test_dirty_tree_refused_and_dry_run_has_no_side_effects():
    repo = make_repo()
    (repo / "scratch.txt").write_text("uncommitted")
    ctx = make_ctx(repo, {"P1": {}}, writer({"src/a.py": "x"}), answers=[])
    assert rp.run_prompt("P1", ctx) == "error"
    ctx.dry_run = True
    assert rp.run_prompt("P1", ctx) == "dry-run"
    assert "agent/P1" not in sh(repo, "git", "branch")


def test_human_feedback_reruns_agent_and_then_approves():
    repo = make_repo()
    calls = []

    def agent(r, text):
        calls.append(text)
        (Path(r) / "src").mkdir(exist_ok=True)
        (Path(r) / "src/a.py").write_text(f"v{len(calls)}")
        return 0, "r"

    ctx = make_ctx(
        repo, {"P1": {"allow": ["src/**"]}}, agent, answers=["f", "use v2 naming", "a"]
    )
    assert rp.run_prompt("P1", ctx) == "approved"
    assert len(calls) == 2 and "use v2 naming" in calls[1]
    assert (repo / "src/a.py").read_text() == "v2"


def test_default_agent_runner_uses_stdin_and_last_message_file():
    repo = make_repo()
    settings = {
        "agent_cmd": [
            sys.executable,
            "-c",
            "import sys; t=sys.stdin.read(); open(sys.argv[1],'w').write('GOT:'+t[:4])",
            "{last_message_file}",
        ],
        "reviewer_cmd": [],
    }
    run_agent, run_review = rp.default_runners(settings, repo)
    rc, msg = run_agent("hello world", repo / ".agent/runs/X", "agent0")
    assert rc == 0 and msg == "GOT:hell"
    assert run_review("p", repo / ".agent/runs/X") == ""


# ---- new features for the updated prompt set
def test_load_specs_merges_files_overrides_and_hides_superseded():
    repo = Path(tempfile.mkdtemp())
    (repo / "docs").mkdir()
    (repo / "docs/a.md").write_text(
        "## P8. Old\n\n```\nold p8\n```\n\n## R3. Old docs\n\n```\nold r3\n```\n"
    )
    (repo / "docs/b.md").write_text(
        "## Standing instructions\n\nStand.\n\n## R3 \u00b7 New docs\n\n```text\nnew r3\n```\n\n## E1 \u00b7 Exp\n\n```text\ne1\n```\n"
    )
    S = {
        "prompts_files": ["docs/a.md", "docs/missing.md", "docs/b.md"],
        "superseded": {"P8": "E1"},
        "sequence": ["E1", "R3"],
    }
    specs, standing = rp.load_specs(repo, S)
    assert set(specs) == {"R3", "E1"}
    assert specs["R3"].text == "new r3" and specs["R3"].source == "docs/b.md"
    assert standing == "Stand."
    assert rp.ordered_ids(specs, S) == ["E1", "R3"]
    assert rp.ordered_ids(specs, {"sequence": ["R3"]}) == ["R3", "E1"]


def test_confirm_must_be_answered_yes():
    repo = make_repo()
    mf = {"P1": {"allow": ["src/**"], "confirm": "decided the deadline?"}}
    ctx = make_ctx(repo, mf, writer({"src/a.py": "x"}), answers=["n"])
    assert rp.run_prompt("P1", ctx) == "blocked"
    assert "agent/P1" not in sh(repo, "git", "branch")
    ctx = make_ctx(repo, mf, writer({"src/a.py": "x"}), answers=["y", "a"])
    assert rp.run_prompt("P1", ctx) == "approved"
    repo2 = make_repo()
    ctx = make_ctx(repo2, mf, writer({"src/a.py": "x"}), answers=["a"], assume_yes=True)
    assert rp.run_prompt("P1", ctx) == "approved"


def test_tmp_placeholder_gives_each_gate_a_fresh_directory():
    repo = make_repo()
    ctx = make_ctx(
        repo,
        {
            "P1": {
                "allow": ["src/**"],
                "gates": ["test -d {tmp}", "touch {tmp}/x && test -f {tmp}/x"],
            }
        },
        writer({"src/a.py": "x"}),
        answers=["a"],
    )
    assert rp.run_prompt("P1", ctx) == "approved"
    repo2 = make_repo()
    ctx = make_ctx(
        repo2,
        {"P1": {"allow": ["src/**"], "gates": ["test -f {tmp}/never"]}},
        writer({"src/a.py": "x"}),
        answers=["r"],
        max_fix=0,
    )
    assert rp.run_prompt("P1", ctx) == "rejected"


def test_repeat_with_force_keeps_step_done_and_records_history():
    repo = make_repo()
    mf = {
        "P1": {"allow": ["src/**"]},
        "P6c": {"allow": ["src/**"], "depends_on": ["P1"]},
    }
    ctx = make_ctx(repo, mf, writer({"src/a.py": "1"}), answers=["a"])
    assert rp.run_prompt("P1", ctx) == "approved"
    ctx.force = True
    ctx.run_agent = lambda text, run_dir, label: writer({"src/b.py": "2"})(repo, text)
    answers_r = iter(["r"])
    ctx.ask = lambda _m: next(answers_r)
    assert rp.run_prompt("P1", ctx) == "rejected"
    e = ctx.state["P1"]
    assert (
        e["status"] == "rejected"
        and e["runs"] == 2
        and e["approved_runs"] == 1
        and len(e["history"]) == 1
    )
    assert rp.is_done(ctx, "P1")  # dependents are not locked out by a failed repeat
    ctx.force = False
    answers_a = iter(["a"])
    ctx.ask = lambda _m: next(answers_a)
    ctx.run_agent = lambda text, run_dir, label: writer({"src/c.py": "3"})(repo, text)
    assert rp.run_prompt("P6c", ctx) == "approved"


def test_standing_instructions_reach_agent_and_reviewer():
    repo = make_repo()
    seen = {}

    def agent(r, text):
        seen["agent"] = text
        return writer({"src/a.py": "x"})(r, text)

    def reviewer(text):
        seen["review"] = text
        return GOOD

    ctx = make_ctx(
        repo,
        {"P1": {"allow": ["src/**"]}},
        agent,
        reviewer=reviewer,
        answers=["a"],
        standing="NO NETWORK EVER",
    )
    assert rp.run_prompt("P1", ctx) == "approved"
    assert (
        "NO NETWORK EVER" in seen["agent"]
        and "docs/PLAN.md" in seen["agent"]
        and "prompt one body" in seen["agent"]
    )
    assert "NO NETWORK EVER" in seen["review"] and "CHARTER" in seen["review"]


def test_plan_excerpt_combines_files_and_sections():
    repo = Path(tempfile.mkdtemp())
    (repo / "docs").mkdir()
    (repo / "docs/new.md").write_text("updated plan " + "z" * 100)
    (repo / "docs/old.md").write_text(
        "## 5. Phases\nfive\n\n## 6. Evaluation\nprotocol text\n\n## 7. Other\nseven\n"
    )
    S = {
        "plan_excerpts": [
            {"file": "docs/new.md", "max_chars": 20},
            {"file": "docs/old.md", "sections": ["6"]},
            {"file": "docs/none.md"},
        ]
    }
    out = rp.build_plan_excerpt(repo, S)
    assert (
        "updated plan" in out
        and "truncated" in out
        and "protocol text" in out
        and "seven" not in out
    )
    assert "none.md" in out and "not found" in out


def test_read_only_prompt_flags_any_change_and_can_skip_base_gates():
    repo = make_repo()
    mf = {"P1": {"allow": [], "skip_base_gates": True}}
    ctx = make_ctx(repo, mf, writer({"src/oops.py": "x"}), answers=["r"], max_fix=0)
    ctx.settings["base_gates"] = ["false"]  # would fail if not skipped
    assert rp.run_prompt("P1", ctx) == "rejected"
    rep = (repo / ".agent/runs/P1/report.md").read_text()
    assert "outside allowed scope: src/oops.py" in rep and "`false`" not in rep
    repo2 = make_repo()
    ctx = make_ctx(
        repo2, mf, writer({}), answers=["a"]
    )  # truly read-only run is approvable
    ctx.settings["base_gates"] = ["false"]
    assert rp.run_prompt("P1", ctx) == "approved"


def test_preset_done_counts_for_dependencies_and_skips_the_agent():
    repo = make_repo()
    calls = []

    def agent(r, text):
        calls.append(text)
        return writer({"src/a.py": "x"})(r, text)

    ctx = make_ctx(
        repo, {"P6c": {"allow": ["src/**"], "depends_on": ["P1"]}}, agent, answers=["a"]
    )
    ctx.settings["preset_done"] = ["P1"]
    assert (
        rp.is_done(ctx, "P1")
        and rp.is_preset_done(ctx, "P1")
        and not rp.is_done(ctx, "P6c")
    )
    assert (
        rp.run_prompt("P1", ctx) == "approved" and calls == []
    )  # skipped, agent never called
    assert (
        rp.run_prompt("P6c", ctx) == "approved" and len(calls) == 1
    )  # dependency satisfied by the preset
    ctx.force = True
    ctx.ask = lambda _m: "r"
    assert rp.run_prompt("P1", ctx) == "rejected"  # --force really reruns a preset step
    assert rp.is_done(ctx, "P1")


def test_shipped_preset_matches_what_was_completed_by_hand():
    import tomllib

    S = tomllib.loads((ROOT / "tools" / "agent" / "plan.toml").read_text())["settings"]
    sequence_presets = ["A1", "T1", "A2", "B1"]
    original_presets = "P0 P1 P2 P3 P4a P4b P4c P5 P6a P6b P6c P6d P7".split()
    assert S["preset_done"] == sequence_presets + original_presets
    # Presets in the active sequence form a prefix, so a fresh --next starts at S1.
    sequence = S["sequence"]
    assert [pid for pid in S["preset_done"] if pid in sequence] == sequence_presets
    assert sequence[: len(sequence_presets) + 1] == [*sequence_presets, "S1"]
