# Installing the prompt-runner harness

A step-by-step guide for macOS with zsh and a uv-managed repo (written for
`/Users/admin/Documents/Projects/arrakis`; change the path if yours differs). Allow about 30 to 45 minutes the first time,
most of it checking Codex.

**Two notes on pasting commands.** The code blocks below contain no trailing `# comments`, because interactive zsh passes
them to the command as arguments and you get errors like `grep: #: No such file`. Paste blocks as they are. Where a step
says "you should see", compare before moving on; if it differs, go to Troubleshooting at the end.

What you end up with: a command that runs the next prompt from `docs/CODEX_PROMPTS_UPDATED.MD` through Codex on its own git
branch, checks the result (tests, lint, which files changed), shows you a report, and merges only after you approve.
Steps A1, T1, A2 and B1 are already marked as done, so the first step it runs is **S1**.

---

## 1. What you need

| Need | Check with | Notes |
|---|---|---|
| macOS, zsh | | Commands are for zsh. |
| git | `git --version` | Any recent version. |
| uv | `uv --version` | You already use it. |
| Python 3.11 or newer | `uv run python --version` | The harness uses `tomllib` (3.11+). You have 3.12. |
| Codex **command-line tool** | `codex --version` | Needs `codex exec`. The Codex desktop app or IDE extension is not enough. See step 5. |
| A reviewer (optional) | `claude --version` | A second model that reviews each step. Without it every step needs your manual approval. See step 6. |

The harness itself uses only the Python standard library. It adds no dependencies to your project.

## 2. Prepare the repository

Go to the project and look at its state.

```bash
cd /Users/admin/Documents/Projects/arrakis
git status
git branch --show-current
```

`git status` must say "nothing to commit, working tree clean". Commit or stash anything else first, because the harness
refuses to run on a dirty tree.

**The harness merges approved steps into whatever branch is checked out when you run it.** If you want your main branch to
stay untouched until you are happy, work on a separate branch:

```bash
git switch -c codex-rounds
```

Create a rollback point:

```bash
git tag pre-harness
```

Check that the files the harness reads exist. File names are case-sensitive on some systems, and these use an upper-case `.MD`.

```bash
ls docs/CODEX_PROMPTS.md docs/CODEX_PROMPTS_UPDATED.MD docs/PLAN.md docs/PLAN_UPDATED_GOAL.MD AGENTS.md
```

You should see all five paths listed. If one is reported missing, either create/rename it or edit the matching names in
`tools/agent/plan.toml` later (settings `prompts_files`, `plan_excerpts` and `protected`). Make sure these docs are
**committed**, not just present.

## 3. Get the baseline green first

The harness runs your standing gates (tests, `ruff check`, `ruff format --check`) after every step. If the project is
already failing them, every step will fail for reasons that have nothing to do with Codex. Prepare the environment and run
them once:

```bash
uv sync --locked --extra dashboard --extra model-bakeoff
uv run --locked --extra dashboard --extra model-bakeoff pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
```

All three should pass. Fix or commit any fixes before continuing. The `uv sync` step also matters because Codex's sandbox
may not be allowed to download packages, so the environment should already be complete.

## 4. Install the harness files

If you installed an earlier version of the harness and edited `tools/agent/plan.toml`, keep a copy of your edits:

```bash
cp tools/agent/plan.toml /tmp/plan.toml.mine
```

(If this is your first install the file does not exist and `cp` will just say so. That is fine.)

Unpack the zip into the repo. Adjust the zip's location if it is not in Downloads:

```bash
unzip -o ~/Downloads/agent-harness.zip -d /Users/admin/Documents/Projects/arrakis
```

This adds `tools/agent/` (the harness) and `tests/test_agent_cli.py` plus `tests/test_agent_orchestrator.py`. It does not
touch your other files. If you kept a copy of an older `plan.toml`, compare and re-apply your own edits:

```bash
diff /tmp/plan.toml.mine tools/agent/plan.toml
```

Add the harness's working folder to `.gitignore` (safe to run more than once):

```bash
touch .gitignore
grep -qxF '.agent/' .gitignore || echo '.agent/' >> .gitignore
```

### Make the harness files pass your lint gates (one-time)

Your standing gates check the whole repo, which now includes the harness files. They were not formatted with your ruff
settings, so format them once:

```bash
uv run ruff format tools tests/test_agent_cli.py tests/test_agent_orchestrator.py
uv run ruff check --fix tools tests/test_agent_cli.py tests/test_agent_orchestrator.py
uv run --locked ruff format --check .
uv run --locked ruff check .
```

The last two should now pass. If `ruff check` still reports rules the harness code breaks (this depends on how strict your
ruff configuration is) and you would rather not touch the harness code, exclude it from ruff instead. In `pyproject.toml`
under the existing `[tool.ruff]` table add:

```toml
extend-exclude = ["tools/agent"]
```

(or the same line at the top level of `ruff.toml` if that is where your config lives), then rerun the two checks. The two
test files are still checked and formatted normally.

### Run the harness's own tests

```bash
uv run pytest -q tests/test_agent_cli.py tests/test_agent_orchestrator.py
```

You should see `42 passed`. They use temporary git repositories and a fake agent; they do not call Codex or the network.
If any fail, stop and see Troubleshooting.

### Commit the harness

```bash
git add tools tests .gitignore
git commit -m "Add prompt-runner harness"
git status
```

`git status` must be clean again. This commit is required: the harness refuses a dirty tree, and Codex is not allowed to
modify `tools/agent/**`.

## 5. Install and test the Codex command-line tool

The harness runs Codex non-interactively with `codex exec`. Check whether you have it:

```bash
codex --version
```

If the command is not found, install it using OpenAI's current instructions. At the time this guide was written the options
were Homebrew (`brew install --cask codex`) or npm (`npm install -g @openai/codex`), but check OpenAI's documentation, since
packaging changes. Then run `codex` once on its own to sign in (ChatGPT account or API key, depending on your plan).

Look at the options your version supports:

```bash
codex exec --help
```

The harness's default command (in `plan.toml`, setting `agent_cmd`) is:

```
codex exec --full-auto --output-last-message {last_message_file} -
```

Confirm your help text shows these three things: an automatic/sandboxed mode (`--full-auto`), a way to write the final
message to a file (`--output-last-message`, possibly `-o`), and reading the prompt from standard input (the `-`). **These flag
names are the harness author's best knowledge and were never run against the real tool.** If yours differ, edit `agent_cmd`
in `tools/agent/plan.toml` (keep the `{last_message_file}` placeholder), and commit the change.

### Smoke test in a throwaway repo (do not skip)

This proves the exact way the harness calls Codex works, without touching your project:

```bash
rm -rf /tmp/codex-smoke
mkdir /tmp/codex-smoke
cd /tmp/codex-smoke
git init -q
echo hi > a.txt
git add -A
git commit -qm init
echo "Create a file named hello.txt containing the word ok. Then reply with the word done." | codex exec --full-auto --output-last-message /tmp/codex-last.md -
cat hello.txt
cat /tmp/codex-last.md
cd /Users/admin/Documents/Projects/arrakis
```

You should see `ok` printed from `hello.txt`, and a short final message such as `done` from the last-message file. If Codex
asks for approval, errors on a flag, or does not create the file, fix `agent_cmd` first. The harness cannot work until this
passes.

## 6. Choose a reviewer (optional but recommended)

The reviewer is a second model that reads each step's diff, check results and Codex's report and says whether the work is on
track against the project rules and plan. It is advisory: the automatic checks, not the reviewer, are what protect you.
**Prefer a different model from the coder**, since two copies of the same model tend to miss the same things.

Option A, Claude Code in print mode:

```bash
claude --version
echo 'Reply with only this JSON and nothing else: {"on_track":"yes","recommendation":"continue"}' | claude -p
```

You should see the JSON come back. If you have the tool, set the reviewer in `tools/agent/plan.toml`:

```toml
reviewer_cmd = ["claude", "-p"]
```

Option B, Codex in read-only mode (same vendor as the coder, so less independent):

```bash
echo 'Reply with only this JSON and nothing else: {"on_track":"yes","recommendation":"continue"}' | codex exec --sandbox read-only --output-last-message /tmp/rev.md -
cat /tmp/rev.md
```

If that works:

```toml
reviewer_cmd = ["codex", "exec", "--sandbox", "read-only", "--output-last-message", "{last_message_file}", "-"]
```

Option C, no reviewer: leave `reviewer_cmd = []`. The harness says "no reviewer configured" and every step waits for your
approval. (Without `--auto-approve` every step waits for you anyway, and all the updated steps are marked `human_required`,
so they would wait even with it.)

The flags in options A and B carry the same caveat as Codex's in step 5: they are my best knowledge of those tools, not
something I ran. Use `claude --help` or `codex exec --help` if a smoke test fails.

You can also try a reviewer on a single run without editing the file by adding `--reviewer-cmd "claude -p"` to the `run`
command. Commit any `plan.toml` edit afterwards.

## 7. Check the settings that depend on your project

Open `tools/agent/plan.toml` and check these:

1. **`preset_done = ["A1", "T1", "A2", "B1"]`.** These are the steps you finished by hand. They count as done for `--next`
   and for `depends_on`. Add or remove ids if that is no longer true.
2. **`base_gates`.** Must match commands that pass in your repo (step 3 proved the shipped ones do).
3. **The pipeline gate.** Your standing instructions say to run the default pipeline with a temporary output directory so
   official results stay unchanged. I left it out because I do not know your pipeline's output option. Find it:

   ```bash
   uv run python -m cardamom.pipeline --help
   ```

   If it has an output-directory option, add a gate to `base_gates`, for example (`{tmp}` becomes a fresh temporary folder):

   ```toml
   "uv run --locked python -m cardamom.pipeline --output-dir {tmp}",
   ```

   If there is no such option, leave it out and rely on the file-scope check, which already flags changes to
   `results/trials.csv` in steps that are not allowed to write results.
4. **The `allow` lists** under each `[prompts.<id>]`. I inferred them from each prompt's text. If a legitimate step is later
   reported as "outside allowed scope", add that path to its `allow` list.

Commit any edits:

```bash
git add tools/agent/plan.toml
git commit -m "Configure harness for this repo"
```

(If you changed nothing, `git commit` will say there is nothing to commit. That is fine.)

## 8. Look before you run

```bash
uv run python tools/agent/run_prompts.py status
```

You should see A1, T1, A2 and B1 as `done(preset)`, S1 onward as `todo`. The original prompts P0 to P7 will show as `todo`
too; they do not matter for the new sequence. If you want the list tidy, record what you finished earlier:

```bash
uv run python tools/agent/run_prompts.py mark-done P0 P1 P2 P3 P4a P4b P4c P5 P6a P6b P6c P6d P7
```

Only list the ones you really completed. Then:

```bash
uv run python tools/agent/run_prompts.py list
uv run python tools/agent/run_prompts.py show S1
uv run python tools/agent/run_prompts.py run --next --dry-run
```

The dry run prints, for the next step (S1): its dependencies, the question you will be asked, the files it is allowed to
change, the protected files, and the gates. It calls nothing and changes nothing.

## 9. First real run

Optional rehearsal on a read-only step (costs a Codex session, changes no code): `run A1 --force`. Any file change would be
flagged as a violation. Good for proving the whole loop (Codex, gates, reviewer, report) works before a step that writes code.

The first real step is S1:

```bash
uv run python tools/agent/run_prompts.py run --next
```

What happens, in order:

1. It asks the confirmation question (S1: have you decided the weekly issue deadline, timezone and ledger location?). Answer
   `y` only if you have. `n` stops with nothing run.
2. It creates a branch `agent/S1`, sends the prompt plus your standing instructions to Codex, and streams Codex's output.
3. It commits what Codex changed, runs the gates, checks which files changed, and sends the reviewer (if configured) the diff.
4. It prints a report and asks `[a]pprove / [r]eject / [f]eedback`.

Read the report. Look at the "Automated checks" section first. When checks or the review raised concerns the menu changes to
`[r]eject (default) / [f]eedback / [a]pprove anyway`, so only choose `a` when you understand the failure.

- `a` merges the branch into your current branch (fast-forward). The step is recorded as done.
- `r` leaves your branch untouched and keeps the work on `agent/S1` for inspection.
- `f` lets you type one line; Codex reruns with your note (up to three times).

Everything is saved under `.agent/runs/S1/`: the report, Codex's full final message, and the logs.

To undo an approved step:

```bash
git log --oneline
git reset --hard <commit-before-the-step>
```

Then rerun it with `run S1 --force` (the harness remembers it as approved otherwise).

## 10. Everyday commands

| Goal | Command |
|---|---|
| See progress | `uv run python tools/agent/run_prompts.py status` |
| Run the next step | `uv run python tools/agent/run_prompts.py run --next` |
| Run a named step | `uv run python tools/agent/run_prompts.py run E1` |
| Preview a step | `uv run python tools/agent/run_prompts.py run E1 --dry-run` |
| Run a range | `uv run python tools/agent/run_prompts.py run --from E1 --to E3` |
| Repeat a step (E2/E3 per group, A1/T1 before D1) | `uv run python tools/agent/run_prompts.py run E2 --force` |
| Record a step you did by hand | `uv run python tools/agent/run_prompts.py mark-done <id>` |
| Read a prompt | `uv run python tools/agent/run_prompts.py show <id>` |
| Skip the "have you decided" questions | add `--assume-yes` |
| Try a reviewer once | add `--reviewer-cmd "claude -p"` |

The run order in the prompts file is A1 to T1 to A2, then B1 and S1, then B2, E1 to E3, L1, D1, O1 to O3 and R3. Repeat E2/E3
once per eligible external group (at most two in this round) and rerun A1 and T1 before D1 if code paths changed. The
harness does not run anything on a schedule, send anything, or push to a remote.

## 11. Troubleshooting

| You see | Cause and fix |
|---|---|
| `zsh: command not found: codex` | Not installed or not on PATH (step 5). Open a new terminal after installing. |
| `zsh: command not found: #` or `grep: #: No such file` | A pasted line ended with a `# comment`. Paste the command without it. |
| `Working tree has uncommitted changes` | Commit or stash them. Files under `.agent/` are ignored. |
| `No prompts found` or `NOTE: prompts file not found` | Names in `prompts_files` do not match your files (case matters: `.MD`). Fix in `plan.toml`. |
| `BLOCKED, depends on X` | Run X first, or `mark-done X` if you completed it by hand. |
| `[FAIL] agent process exit code` | Codex failed to run. Open `.agent/runs/<id>/agent0.log`. Usually a wrong flag, login or network problem; repeat step 5. |
| Gates fail on the first step with `ruff format` or `ruff check` listing `tools/` or `tests/test_agent_*` | Step 4 formatting was skipped. Run it and commit. |
| Gates fail with the same error on every step | The baseline is not green (step 3), or a gate command does not match your repo. |
| `outside allowed scope: <path>` for a change you consider legitimate | Add the path to that step's `allow` list in `plan.toml`, commit, rerun. |
| `protected path changed: <path>` | Codex tried to edit the plan, prompts, baseline, raw data, `AGENTS.md` or the harness. Reject or give feedback. |
| Report says "reviewer output could not be parsed" | The reviewer did not return JSON. Read `.agent/runs/<id>/review.log`, try the smoke test in step 6, or use another reviewer or none. |
| `fatal: Not possible to fast-forward` on approval | Your branch gained commits while the step was running. Merge manually with `git merge agent/<id>`, or reject and rerun. |
| Codex says it cannot run `uv` or tests inside its sandbox | Run `uv sync --locked --extra dashboard --extra model-bakeoff` yourself first (step 3). The harness's own gates run outside Codex's sandbox. |
| A step seems stuck | Each Codex attempt is killed after `agent_timeout` seconds (3600 by default). Press Ctrl-C to stop sooner, then `git switch` back to your branch. |
| `unknown prompt ids (ignored)` | `preset_done` names an id that is not in the prompt files. Correct it. |

If a run is interrupted, your original branch is untouched. Delete leftovers with `git branch -D agent/<id>`, then rerun.

## 12. Uninstall

```bash
git rm -r tools/agent tests/test_agent_cli.py tests/test_agent_orchestrator.py
rm -rf .agent
git commit -m "Remove prompt-runner harness"
```

## 13. What has and has not been verified

Verified in testing: the prompt parser on your updated file (all 15 prompts), merge/override/superseded handling, sequence,
`--next`, the preset, dependencies, confirmations, scope and protected-file checks, repeated steps, the whole 15-step flow
through the real command line with a fake agent and reviewer, and the exact prompts sent to the agent and reviewer.

**Not verified:** the real `codex exec` and reviewer command flags, how Codex behaves under the harness, and ruff
formatting of the harness files (done in step 4 on your machine). Treat steps 5 and 6 as required checks, not formalities.
