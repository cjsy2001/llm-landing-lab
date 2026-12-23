# Verification log: Eval Rigor

> seq: 002 · eval-rigor · created 2026-12-23 (T001)
>
> Facts found during the tasks. plan.md and research.md are frozen after the plan phase, so a fact, a
> measured value or a choice a task had to make is recorded here. This file is not a lifecycle artefact and
> is not hashed by the lifecycle.
>
> Status is one of `pending`, `verified`, `failed` (say which fallback was applied) or `replaced` (a value
> changed; give the new one). Ids: `V-NNN` for a fact of this file, or the id of the assumption (`A-NNN`) or
> analysis finding (`G-NN`, `analysis/cross-artifact-analysis-2026-12-23-2.md`) the row closes.

## Facts

| ID | Task | Status | Date | Source (command or file) | Result |
|---|---|---|---|---|---|
| V-001 | T001 | verified | 2026-12-23 | `git check-ignore -q eval/reports/series/.gitkeep; echo $?` | 1: not ignored, after `!eval/reports/series/` was added to `.gitignore` (0 before the change) |
| V-002 | T001 | verified | 2026-12-23 | `git check-ignore -q eval/reports/series/rag/series.json; echo $?` | 1: an Azure series file can be committed (0 before the change) |
| V-003 | T001 | verified | 2026-12-23 | `git check-ignore -q eval/reports/stub/series/ci/series.json; echo $?` | 0: a stub series stays ignored, before and after the change |
| V-004 | T003 | verified | 2026-12-23 | `src/hrbot/eval/runner.py` (`run_eval`), `tests/unit/test_eval.py::test_run_eval_measures_full_coverage_of_the_first_retrieval` | Coverage is one extra retrieval of the question per case in both modes, at `TOP_K` and with `settings.relevance_threshold` as the pipeline's first retrieval uses, after the timed part (not in `latency_ms`), with no chat call. On Azure that is one more embedding call per case, which R-07's chat-call estimate does not count |
| V-005 | T003 | verified | 2026-12-23 | `src/hrbot/eval/runner.py`, `src/hrbot/eval/metrics.py` (`_metrics`) | A case whose question the content filter refuses to embed gets `full_coverage: null`. A subset has `full_source_coverage` only when every one of its cases was measured, so `check_eval.py --max-full-coverage` fails closed on a partly measured subset |
| V-006 | T002, T003 | verified | 2026-12-23 | `src/hrbot/eval/metrics.py` (`summarize`), the unchanged spec 001 tests | In a run report `all`, `single` and `multi` are always present; `chained`, `wide`, `personal` and `headline` only when they have a case. The plan states this for `series.json` only; the spec 001 tests compare the subset keys exactly, so run reports follow the same rule |
| V-007 | T003 | verified | 2026-12-23 | `src/hrbot/eval/report.py` (`build_report`), `scripts/check_eval.py` | A report always has the key `eval_set_sha256`; it is `null` when `run_eval` is called without one (tests), and the `hrbot eval` command always sets it. `check_eval.py` accepts a missing key (spec 001 reports), `null` or a non-empty string |
| V-008 | T003 | verified | 2026-12-23 | `scripts/check_eval.py`; `uv run pytest -q` → 730 passed | Behaviour change beyond the plan: a limit of `0` (`--max-refused 0`, `--max-full-coverage 0`) used to compare equal to "not given" and was ignored; it is now applied. The Markdown run report has rows for the new subsets but no coverage column; coverage is in the JSON |
| V-009 | T007 | verified | 2026-12-23 | `specs/002-eval-rigor/hard-cases.md`; a script over that file and `eval/sets/v2.jsonl` (run by the authoring agent) | The table of case id, sources and quoted facts that T007's plan asks for is in `hard-cases.md` (a new file, 32 cases). 97 quotes checked verbatim against the source documents, 0 misses; all 13 bridging terms of the chained cases are in the linking document and not in the question |
| V-010 | T007 | verified | 2026-12-23 | `uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset chained`, then `--subset wide`, then `--subset personal`, on the stub index | chained 12 cases, covered 3, share 0.2500; wide 10 cases, covered 1, share 0.1000; personal 10 cases, covered 8, share 0.8000 (information only). No case was rewritten to lower a share. The stub matches words, not meaning (in HC-001, HC-002, HC-007 and HC-012 it finds neither needed document), so the Azure shares of T022 may be higher |
| V-011 | T007 | verified | 2026-12-23 | `src/hrbot/agent/tools/leave_balance.py` (`employee_for`), `src/hrbot/config.py` (`env` defaults to `local`) | The figures of the personal cases hold only for employee E-1001. With `ENV=azure` the balance tool picks an employee by a hash of the caller's id, so the Azure series (T014, T020) must run with `PROVIDER=azure` and without `ENV=azure` |
| V-012 | T007 | verified | 2026-12-23 | the authoring agent's check of each question against the HR-domain gate on the stub | Ten questions were reworded so that each holds an HR keyword that is not its bridging term; none is refused as `off_topic` on the stub. `check_data.py` does not test this for hard cases, so T022 repeats the check for any case it rewrites |
| V-013 | T007 | verified | 2026-12-23 | review of the 32 cases by the orchestrator | `HC-009` has three sources; its `hops` was set from 2 to 3. Cases for T022 to look at again: `HC-003` (the working-hours document nearly answers alone), `HC-008` (the pay date is computed: 25 April 2027 is a Sunday, and no public holiday is assumed on 23 April), `HC-012` (the $500 approval limit of the expense policy is applied to a learning claim). Two inconsistencies in the corpus that no expected answer depends on: unpaid leave needs 12 months of service in `leave/unpaid.md` but `leave/parental.md` offers it under 6 months; a report is acknowledged in 2 business days in `conduct/anti-harassment.md` and in 5 in `conduct/code-of-conduct.md` |
| V-014 | T009 | verified | 2026-12-23 | `src/hrbot/eval/runner.py` (`run_series`), `src/hrbot/eval/series.py` | Choices the plan left open: the summary covers every run file of the folder, so `--runs` lower than the runs present runs nothing, deletes nothing and reports the higher `n_runs`; `cases` in `series.json` is keyed by case id; a case's `full_coverage` is `null` when the runs disagree; `--fresh` deletes only after the cases, index and identity have loaded; each new run is checked against the identity before it is written, so a commit made during a series stops it. `git_sha` is HEAD, so uncommitted changes do not stop a resume (G-05) |

## Open findings of the second analysis, by task

| ID | Task | Status | Date | Source | Result |
|---|---|---|---|---|---|
| G-01 | T009, T013 | pending | 2026-12-23 | T009 part: `make eval-series MODE=rag RUNS=2 SERIES=t009 EVAL_SET=eval/sets/v2.jsonl LIMIT=10` on a stub series written before commit f724ac8, then the same with `FRESH=1`; `tests/unit/test_series.py` | T009 part verified: after a commit the stale stub series is refused (`run-01.json: git_sha differs from the series`, exit 1 from `hrbot`, 2 from `make`) and `FRESH=1` starts it again (exit 0). `--fresh` with `PROVIDER=azure` exits 1 before any provider call. Still open: T013 must use `--fresh` in the stub series commands of `make doccheck` |
| G-02 | T009 | verified | 2026-12-23 | `find eval/reports -type f -newer <mark>` after a series run; `tests/unit/test_series.py` | A series run wrote only `run-01`, `run-02` and `series`, each as `.json` and `.md`, into its folder; no `latest-<mode>.*` was written or changed |
| G-03 | T019 | pending | | | |
| G-04 | T007 | verified | 2026-12-23 | V-010 | The stub shares are 0.2500 (chained) and 0.1000 (wide) with the 33 documents, so the question did not arise in T007: no document was added. The stub share stays an aid; the document decision, if any, is T022's |
| G-05 | T020 | pending | | | |
| G-06 | T012 | pending | | | |
| G-07 | T002, T003 | verified | 2026-12-23 | `tests/unit/test_eval.py::test_summarize_counts_each_kind_and_headline`; `src/hrbot/eval/metrics.py` (`summarize`) | `single` holds only kind `single` and `multi` only kind `multi`; a one-hop `personal` case is in neither |
