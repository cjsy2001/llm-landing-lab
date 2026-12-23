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

## Open findings of the second analysis, by task

| ID | Task | Status | Date | Source | Result |
|---|---|---|---|---|---|
| G-01 | T009, T013 | pending | | | |
| G-02 | T009 | pending | | | |
| G-03 | T019 | pending | | | |
| G-04 | T007 | pending | | | |
| G-05 | T020 | pending | | | |
| G-06 | T012 | pending | | | |
| G-07 | T002, T003 | verified | 2026-12-23 | `tests/unit/test_eval.py::test_summarize_counts_each_kind_and_headline`; `src/hrbot/eval/metrics.py` (`summarize`) | `single` holds only kind `single` and `multi` only kind `multi`; a one-hop `personal` case is in neither |
