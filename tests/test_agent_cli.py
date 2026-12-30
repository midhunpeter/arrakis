"""End-to-end tests of tools/agent/run_prompts.py as a subprocess: real CLI, real plan.toml, real git.
A fake agent process stands in for Codex. No network, no models."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = "tools/agent/run_prompts.py"

OLD = """## P0. Orient

```
old p0
```

## P8. Old exogenous

```
old p8
```

## R3. Old docs sync

```
old r3
```
"""

FAKE = """import os, sys
from pathlib import Path
sys.stdin.read()
for item in filter(None, os.environ.get("FAKE_WRITE", "").split("|")):
    path, _, content = item.partition("=")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
Path(sys.argv[1]).write_text("fake report")
"""


def _updated_md():
    for name in ("CODEX_PROMPTS_UPDATED.MD", "CODEX_PROMPTS_UPDATED.md"):
        f = ROOT / "docs" / name
        if f.exists():
            return f.read_text()
    ids = [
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
    parts = [
        "# Codex prompts after P7\n\n## Standing instructions for each block\n\nUse temp dirs.\n"
    ]
    parts += [
        f"## {i} \u00b7 Title {i}\n\n```text\nFollow standing instructions. Task {i}.\n```\n"
        for i in ids
    ]
    return "\n".join(parts)


def sh(cwd, *a):
    return subprocess.run(
        a, cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def scratch(preset=False):
    """A throwaway git repo with the real harness. By default the real plan.toml's `preset_done` is emptied so tests
    start from a blank slate; pass preset=True to keep the shipped preset."""
    d = Path(tempfile.mkdtemp())
    shutil.copytree(
        ROOT / "tools" / "agent",
        d / "tools" / "agent",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    if not preset:
        import re

        pt = d / "tools" / "agent" / "plan.toml"
        pt.write_text(
            re.sub(
                r"^preset_done = \[.*?\]",
                "preset_done = []",
                pt.read_text(),
                flags=re.M | re.S,
            )
        )
    (d / "docs").mkdir()
    (d / "docs/CODEX_PROMPTS.md").write_text(OLD)
    (d / "docs/CODEX_PROMPTS_UPDATED.MD").write_text(_updated_md())
    (d / "docs/PLAN.md").write_text("## 6. Evaluation protocol\n\nrules\n")
    (d / "docs/PLAN_UPDATED_GOAL.MD").write_text("updated plan")
    (d / "README.md").write_text("r")
    (d / ".gitignore").write_text(".agent/\n__pycache__/\n")
    for c in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "t@t"],
        ["config", "user.name", "t"],
        ["add", "-A"],
        ["commit", "-q", "-m", "init"],
    ):
        sh(d, "git", *c)
    fake = d.parent / f"fake_agent_{d.name}.py"
    fake.write_text(FAKE)
    return d, fake


def cli(repo, fake, args, stdin="", write=""):
    cmd = [sys.executable, CLI, *args]
    if "run" in args and "--dry-run" not in args:
        cmd += [
            "--no-review",
            "--base-gate",
            "true",
            "--agent-cmd",
            f"{shlex.quote(sys.executable)} {shlex.quote(str(fake))} {{last_message_file}}",
        ]
    env = dict(os.environ, FAKE_WRITE=write)
    return subprocess.run(
        cmd, cwd=repo, input=stdin, capture_output=True, text=True, env=env, timeout=120
    )


def state(repo):
    return json.loads((repo / ".agent/state.json").read_text())


def test_cli_list_shows_updated_prompts_and_hides_superseded():
    repo, fake = scratch()
    r = cli(repo, fake, ["list"])
    assert r.returncode == 0, r.stderr
    for pid in [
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
        "P0",
    ]:
        assert f"\n{pid} " in "\n" + r.stdout, pid
    assert "P8    (superseded by E1, E2, E3; hidden)" in r.stdout
    assert "old r3" not in r.stdout and "<docs/CODEX_PROMPTS_UPDATED.MD>" in r.stdout
    out = "\n" + r.stdout
    assert (
        out.index("\nA1 ") < out.index("\nT1 ") < out.index("\nR3 ")
    )  # sequence order
    shown = cli(repo, fake, ["show", "R3"])
    assert "<docs/CODEX_PROMPTS_UPDATED.MD>" in shown.stdout  # later file overrides
    assert "superseded by" in cli(repo, fake, ["show", "P8"]).stderr


def test_cli_dry_run_has_no_side_effects_and_shows_rules():
    repo, fake = scratch()
    r = cli(repo, fake, ["run", "A1", "--dry-run"])
    assert (
        r.returncode == 0
        and "DRY RUN A1" in r.stdout
        and "allowed paths : []" in r.stdout
    )
    assert "agent/A1" not in sh(repo, "git", "branch")
    r = cli(repo, fake, ["run", "A2", "--dry-run"])
    assert "BLOCKED, depends on T1" in r.stdout


def test_cli_next_walks_the_sequence_and_merges_approved_work():
    repo, fake = scratch()
    r = cli(
        repo, fake, ["run", "--next"], stdin="a\n"
    )  # A1: read-only, nothing changes
    assert r.returncode == 0, r.stdout + r.stderr
    assert state(repo)["A1"]["status"] == "approved"
    r = cli(
        repo,
        fake,
        ["run", "--next"],
        stdin="a\n",
        write="tests/test_regress.py=def test_x():\n    pass\n",
    )
    assert r.returncode == 0, r.stdout + r.stderr  # T1 depends on A1: now allowed
    assert state(repo)["T1"]["status"] == "approved"
    assert (repo / "tests/test_regress.py").exists()
    assert sh(repo, "git", "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert "agent(T1)" in sh(repo, "git", "log", "--oneline")
    st = cli(repo, fake, ["status"]).stdout
    assert "A1    approved" in st and "T1    approved" in st and "A2    todo" in st


def test_cli_dependency_and_superseded_are_enforced():
    repo, fake = scratch()
    r = cli(repo, fake, ["run", "T1"])
    assert r.returncode == 1 and "depends on A1" in r.stdout
    r = cli(repo, fake, ["run", "P8"])
    assert r.returncode != 0 and "superseded by E1, E2, E3" in r.stderr
    assert "agent/T1" not in sh(repo, "git", "branch")


def test_cli_read_only_prompt_rejects_any_file_change():
    repo, fake = scratch()
    r = cli(
        repo, fake, ["run", "A1", "--max-fix", "0"], stdin="r\n", write="src/oops.py=x"
    )
    assert (
        r.returncode == 1
        and "rejected" in r.stdout
        and "outside allowed scope: src/oops.py" in r.stdout
    )
    assert not (repo / "src/oops.py").exists()
    assert state(repo)["A1"]["status"] == "rejected"


def test_cli_protected_plan_and_prompts_cannot_be_edited():
    repo, fake = scratch()
    cli(repo, fake, ["mark-done", "A1", "T1"])
    r = cli(
        repo,
        fake,
        ["run", "A2", "--assume-yes", "--max-fix", "0"],
        stdin="r\n",
        write="docs/PLAN_UPDATED_GOAL.MD=tampered|docs/CODEX_PROMPTS_UPDATED.MD=tampered|tools/agent/plan.toml=x|src/ok.py=1",
    )
    assert r.returncode == 1
    for p in (
        "docs/PLAN_UPDATED_GOAL.MD",
        "docs/CODEX_PROMPTS_UPDATED.MD",
        "tools/agent/plan.toml",
    ):
        assert f"protected path changed: {p}" in r.stdout, p
    assert (repo / "docs/PLAN_UPDATED_GOAL.MD").read_text() == "updated plan"
    assert not (repo / "src/ok.py").exists()  # rejected branch never merged


def test_cli_confirm_declined_and_assumed_yes():
    repo, fake = scratch()
    cli(repo, fake, ["mark-done", "A1", "T1"])
    r = cli(repo, fake, ["run", "A2"], stdin="n\n")
    assert r.returncode == 1 and "not confirmed" in r.stdout and "4 weeks" in r.stdout
    assert "agent/A2" not in sh(repo, "git", "branch")
    r = cli(
        repo,
        fake,
        ["run", "A2", "--assume-yes"],
        stdin="a\n",
        write="src/manifest.py=x=1\n",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert (repo / "src/manifest.py").exists() and state(repo)["A2"][
        "status"
    ] == "approved"


def test_cli_repeat_with_force_for_multi_group_steps():
    repo, fake = scratch()
    cli(repo, fake, ["mark-done", "A1", "T1", "A2", "E1"])
    for i in (1, 2):
        r = cli(
            repo,
            fake,
            ["run", "E2", "--assume-yes", "--force"],
            stdin="a\n",
            write=f"src/cardamom/exog/g{i}.py=x\n",
        )
        assert r.returncode == 0, r.stdout + r.stderr
    e = state(repo)["E2"]
    assert e["runs"] == 2 and e["approved_runs"] == 2 and len(e["history"]) == 1
    assert (repo / "src/cardamom/exog/g1.py").exists() and (
        repo / "src/cardamom/exog/g2.py"
    ).exists()
    r = cli(repo, fake, ["run", "E2", "--assume-yes"], stdin="")
    assert "already approved" in r.stdout and state(repo)["E2"]["runs"] == 2


def test_cli_results_only_allowed_for_experiment_steps():
    repo, fake = scratch()
    cli(repo, fake, ["mark-done", "A1", "T1", "A2"])
    r = cli(
        repo,
        fake,
        ["run", "B1", "--max-fix", "0"],
        stdin="r\n",
        write="results/trials.csv=tampered",
    )
    assert (
        "outside allowed scope: results/trials.csv" in r.stdout
    )  # a code step must not touch trial logs
    r = cli(
        repo,
        fake,
        ["run", "B2", "--max-fix", "0"],
        stdin="a\n",
        write="results/calibration_comparison.csv=a,b\n1,2\n|results/trials.csv=x\n|src/b2.py=1",
    )
    assert r.returncode == 0, r.stdout + r.stderr  # experiment step may write results/
    assert "expected files exist" not in r.stdout
    r = cli(
        repo,
        fake,
        ["run", "E1", "--assume-yes", "--max-fix", "0"],
        stdin="r\n",
        write="src/only.py=1",
    )
    assert (
        "missing: results/ablation.csv" in r.stdout
    )  # expected deliverable absent -> flagged


def test_cli_preset_steps_count_as_done_and_next_starts_after_them():
    repo, fake = scratch(preset=True)
    st = cli(repo, fake, ["status"]).stdout
    for pid in ("A1", "T1", "A2", "B1"):
        assert f"{pid}    done(preset)" in st, st
    assert "S1    todo" in st
    lst = cli(repo, fake, ["list"]).stdout
    assert "A1" in lst and "(done: preset)" in lst
    # S1 depends on B1 (a preset), so it can run; the first --next step is S1, and A1..B1 are never executed
    r = cli(
        repo,
        fake,
        ["run", "--next", "--assume-yes"],
        stdin="a\n",
        write="src/cardamom/ledger.py=x=1\n",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "agent(S1)" in sh(repo, "git", "log", "--oneline")
    assert state(repo)["S1"]["status"] == "approved" and "A1" not in state(repo)
    r = cli(repo, fake, ["run", "A1"])
    assert r.returncode == 0 and "marked done in plan.toml (preset_done)" in r.stdout
    assert "agent/A1" not in sh(repo, "git", "branch")


def test_cli_preset_step_can_be_repeated_with_force():
    repo, fake = scratch(preset=True)
    r = cli(repo, fake, ["run", "A1", "--force", "--max-fix", "0"], stdin="a\n")
    assert r.returncode == 0, r.stdout + r.stderr
    assert state(repo)["A1"]["status"] == "approved" and state(repo)["A1"]["runs"] == 1


def test_cli_unknown_preset_id_is_reported_not_fatal():
    import re

    repo, fake = scratch(preset=True)
    pt = repo / "tools/agent/plan.toml"
    pt.write_text(
        re.sub(
            r"^preset_done = \[.*?\]",
            'preset_done = ["A1", "ZZ9"]',
            pt.read_text(),
            flags=re.M | re.S,
        )
    )
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-q", "-m", "edit plan")
    r = cli(repo, fake, ["status"])
    assert r.returncode == 0 and "unknown prompt ids (ignored): ['ZZ9']" in r.stdout
