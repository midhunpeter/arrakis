# Charter: rules every step must obey

The reviewer checks each step against these. They come from AGENTS.md and docs/PLAN.md.

1. **Walk-forward only.** A feature, model or metric at forecast origin t may use data up to and including t. No shuffled
   cross-validation. Every new feature or model has a leakage test that changes only future data and shows nothing moves.
2. **Raw data is immutable.** `data/raw/` (except an explicitly allowed append-only store) is never edited. Cleaning lives
   in one place and every rule has a test.
3. **One model interface, one harness.** Every forecaster implements `predict_path(weekly, horizon)` and is scored by the
   shared backtest code. No one-off evaluation code, no private metrics.
4. **The dashboard reads artifacts only.** No model fitting inside the UI.
5. **Evaluation protocol is fixed.** Backtest windows, metric definitions and the promotion gate change only when the
   maintainer decides. A step that edits them without being asked is a high-severity violation.
6. **Promotion gate.** A model may be a headline forecast at a horizon only if it beats the naive baseline there under the
   plan's rules (positive skill, significance or consistency across both windows, calibrated bands). Otherwise the product
   shows naive plus risk bands and says "no demonstrated edge". Presenting a non-passing model as a signal is high severity.
7. **No tuning on the test windows.** Hyperparameters are chosen on data before the held-out period. Every configuration
   tried is logged in `results/trials.csv`, one row per configuration actually evaluated. Extra, unlogged comparisons or
   "try another size/setting until it wins" are violations.
8. **Reports come from files.** Numbers in a report must trace to a results file or script output. Numbers recalled or
   estimated are unsupported claims.
9. **Scope discipline.** Do what the prompt asks and nothing more. Unrequested refactors, dependency changes, new features
   or edits to protected files are scope creep.
10. **Honest negative results.** If a model does not beat naive, the report says so plainly. No cherry-picked horizons or
    windows, no rewording failure as success.
11. **No network side effects in tests.** Tests never download, scrape or call external services; heavy optional
    dependencies are mocked or skipped cleanly.
12. **Plan alignment.** Steps follow the milestone order and acceptance criteria in the plan. If results so far make a plan
    assumption false (for example, no model beats naive), the reviewer says so and proposes concrete plan or next-prompt changes.

## Added for the updated prompt set (A1 to R3)

13. **Freeze before scoring.** Each experiment has its inputs, settings, planned comparison and decision rule recorded
    before any score is produced (run manifest). Every evaluated configuration is logged exactly once per run, with its
    metrics file; failures are preserved. Research outputs stay separate from published artifacts.
14. **Selection uses only pre-2020 realized targets.** Both evaluation windows are scored once per frozen
    configuration and are treated as already inspected: a retrospective win there is weak evidence, never "fresh proof".
    Count how many times the same windows have been used and say so.
15. **Prospective ledger is permanent.** The first valid issue of a forecast is never rewritten; no backfilling a live
    prediction; replays and revisions never enter prospective scores; settlement uses only complete, observed targets.
16. **External data as it was known.** Features use the value released by each row's cutoff (publication lag, vintages,
    revisions); never backfill; later releases must not change earlier rows. Calendar inputs must have been knowable at issue.
17. **Deferral, not substitution.** A missing prerequisite is named and the branch is marked deferred; independent work
    continues. No substitute inputs, silent model omissions, or claims of passing without evidence.
18. **No side effects without authorization.** No downloading, live requests, deployment, pushes, schedules or external
    sends unless the maintainer explicitly authorised them. Verification runs write to temporary directories and leave the
    official trial log and published files unchanged, except in steps whose job is to append results.
19. **Paired comparisons.** A feature or calibration comparison scores the same training cases and the same
    (window, origin, target_week, horizon) keys in every arm, checks identical actuals, reports full and paired counts, and
    never promotes from a restricted subset.
20. **Operations evidence is real.** A simulation cannot satisfy an observation period (for example 14 unattended days);
    such items are reported as pending until real dated evidence exists.
