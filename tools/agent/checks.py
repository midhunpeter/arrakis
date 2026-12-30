"""Deterministic checks: shell gates, file-scope rules, baseline reproduction."""

from __future__ import annotations

import csv
import math
import re
import subprocess
from pathlib import Path


def glob_re(pat: str) -> re.Pattern:
    out, i = [], 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
            continue
        if pat.startswith("**", i):
            out.append(".*")
            i += 2
            continue
        c = pat[i]
        out.append("[^/]*" if c == "*" else "[^/]" if c == "?" else re.escape(c))
        i += 1
    return re.compile("^" + "".join(out) + "$")


def match_any(path: str, pats) -> bool:
    return any(glob_re(p).match(path) for p in pats)


def run_shell(cmd: str, cwd, timeout: int = 1800) -> tuple[int, str]:
    try:
        p = subprocess.run(
            cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s"
    return p.returncode, (p.stdout + p.stderr)[-6000:]


def scope_issues(changed: list[str], allow, protected, allow_protected) -> list[str]:
    issues = []
    for f in changed:
        if match_any(f, protected) and not match_any(f, allow_protected):
            issues.append(f"protected path changed: {f}")
        elif not (match_any(f, allow) or match_any(f, allow_protected)):
            issues.append(f"outside allowed scope: {f}")
    return issues


def missing_files(expected, cwd) -> list[str]:
    return [f for f in expected if not (Path(cwd) / f).exists()]


def csv_equal(a: Path, b: Path, rtol: float = 1e-9) -> tuple[bool, str]:
    if not a.exists() or not b.exists():
        return False, f"missing file: {a if not a.exists() else b}"
    with a.open(newline="") as fa, b.open(newline="") as fb:
        ra, rb = list(csv.reader(fa)), list(csv.reader(fb))
    if len(ra) != len(rb):
        return False, f"row count {len(ra)} vs {len(rb)}"
    if ra and ra[0] != rb[0]:
        return False, "header differs"
    for i, (x, y) in enumerate(zip(ra, rb)):
        if len(x) != len(y):
            return False, f"row {i}: column count differs"
        for j, (u, v) in enumerate(zip(x, y)):
            if u == v:
                continue
            try:
                if math.isclose(float(u), float(v), rel_tol=rtol, abs_tol=1e-12):
                    continue
            except ValueError:
                pass
            return False, f"row {i} col {j}: {u!r} vs {v!r}"
    return True, "identical"


def baseline_check(pairs, cwd) -> list[tuple[str, bool, str]]:
    res = []
    for produced, reference in pairs:
        ok, why = csv_equal(Path(cwd) / produced, Path(cwd) / reference)
        res.append((f"{produced} == {reference}", ok, why))
    return res
