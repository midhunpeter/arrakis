# Prompt-runner harness

Runs prompts from `docs/CODEX_PROMPTS.md` and `docs/CODEX_PROMPTS_UPDATED.MD` one at a time through Codex, checks the
result automatically, asks a reviewer model whether the project is still going the right way, and stops for your
approval before anything is merged.

```
confirm decisions -> prerequisites/dependencies -> branch agent/<id> -> Codex runs the prompt -> commit
   -> deterministic gates (tests, lint, scope, protected files, expected files) -> [one automatic fix attempt]
   -> direction review (reviewer model, advisory) -> report -> YOU approve / give feedback / reject
   -> approve = fast-forward merge into your branch; reject = branch kept, your branch untouched
```

## Install or update
**Full step-by-step guide: [INSTALL.md](INSTALL.md).** In short:
1. Copy `tools/agent/` and `tests/test_agent_*.py` into the repo. **If you edited `plan.toml` before, merge your edits** instead of
   overwriting it blindly.
2. `.agent/` must be in `.gitignore`.
3. **Commit everything**, including `docs/CODEX_PROMPTS_UPDATED.MD` and `docs/PLAN_UPDATED_GOAL.MD`. The harness refuses to run on a
   dirty tree, and the plan, both prompt files, `AGENTS.md` and `tools/agent/**` are protected from edits by Codex.
4. Check the flags in `plan.toml` against your CLIs (`codex exec --help`, `claude --help`). `agent_cmd` and the reviewer presets
   are the author's best knowledge and were **not** run against real tools.
5. `uv run pytest -q tests/test_agent_orchestrator.py tests/test_agent_cli.py`

## Daily use
Steps A1, T1, A2 and B1 are preset as done in `plan.toml` (`preset_done`), so `run --next` starts at S1.
```bash
uv run python tools/agent/run_prompts.py mark-done P0 P1 P2 P3 P4a P4b P4c P5 P6a P6b P6c P6d P7
uv run python tools/agent/run_prompts.py status
uv run python tools/agent/run_prompts.py run A1 --dry-run     # shows scope, gates, dependencies, confirmation; runs nothing
uv run python tools/agent/run_prompts.py run --next           # next unapproved step of the sequence (A1, T1, A2, B1, ...)
uv run python tools/agent/run_prompts.py run --from A1 --to A2
uv run python tools/agent/run_prompts.py run E2 --force       # repeat a step (E2/E3 per external group, A1/T1/D1 again later)
```
At each step you see the report (also saved to `.agent/runs/<id>/report.md`, with the agent's full final message beside it)
and answer: `a` approve, `r` reject (default), `f` feedback (Codex reruns with your note, up to 3 rounds).
**When checks or the review raised concerns, `a` means "approve anyway".** Read the report first.

## What is configured in `plan.toml`
| Setting | Meaning |
|---|---|
| `prompts_files` | Merged in order; a later file overrides the same id (the updated `R3` replaces the old one) |
| `superseded` | Original prompts replaced by the new set (P8, P9, R1, R2): hidden and not runnable |
| `sequence` | Order for `--next` and `--from/--to` (A1 → T1 → A2 → B1 → S1 → B2 → E1 → E2 → E3 → L1 → D1 → O1 → O2 → O3 → R3) |
| `preset_done` | Steps completed by hand before the harness existed (A1, T1, A2, B1): count as done, `--force` repeats them |
| `standing_section` | The prompts file's "Standing instructions" section is appended to every agent prompt and shown to the reviewer |
| `plan_excerpts` | What the reviewer sees of the plan: the updated plan plus section 6 of the original |
| `base_gates` | The three gates from the standing instructions (pytest with both extras, ruff check, ruff format) |
| `protected` | Paths no step may change unless the step lists them in `allow_protected` |

Per prompt (`[prompts.<id>]`): `allow` (paths the step may change; `[]` = read-only), `depends_on`, `confirm` (a decision only you can
make, asked as y/N before anything runs; skip with `--assume-yes`), `expect_files`, `gates`, `skip_base_gates`, `evidence`
(results files shown to the reviewer so it can verify the agent's numbers), `human_required`, `note` (what good looks like).
`{tmp}` in a gate command becomes a fresh temporary directory.

The `allow` lists were inferred from each prompt's text. In particular `results/**` is allowed only for steps that append
results (B2, E1, E3, L1), so a code step that touches the trial log is flagged. If a step legitimately needs another path
you will see a scope failure: widen `allow` and rerun.

## What is automatic and what is not
| Check | Kind | Effect |
|---|---|---|
| Tests, lint, format, extra gates | deterministic | failure -> one automatic fix attempt, then asks you |
| Changes only within the step's `allow` list; protected files untouched | deterministic | violation counts as a failed check |
| Expected deliverable files exist | deterministic | missing file counts as a failed check |
| Dependencies approved, confirmations answered, prerequisites present | deterministic | step is blocked and says what is missing |
| Direction review against `charter.md` (rules 1 to 20) and the plan | **reviewer model, advisory** | verdict, rule violations, unverified claims, suggested plan changes |

`--auto-approve` merges a step by itself only if every check passed, the reviewer said on track + continue with no high-severity
violation, and the step is not `human_required`. In this manifest every updated step is `human_required`, so nothing is auto-approved.

## Not done for you
- **Pipeline gate.** The standing instructions require running the default pipeline with a temporary output directory. Add a gate
  such as `"uv run --locked python -m cardamom.pipeline --output-dir {tmp}"` once you know your pipeline's output option.
- **Reviewer.** `reviewer_cmd` ships empty (manual approval for everything). Prefer a different model family than the coder.
- A reviewer can miss things, especially look-ahead leakage. Its verdict is a second opinion, not proof.
- Nothing edits the plan or prompts automatically; `plan_adjustments` are suggestions for you to act on.
- The O3 observation period (14 unattended days) cannot be satisfied by any run of this harness; it must be real elapsed time.
