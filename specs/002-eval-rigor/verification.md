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

## Open findings of the second analysis, by task

| ID | Task | Status | Date | Source | Result |
|---|---|---|---|---|---|
| G-01 | T009, T013 | pending | | | |
| G-02 | T009 | pending | | | |
| G-03 | T019 | pending | | | |
| G-04 | T007 | pending | | | |
| G-05 | T020 | pending | | | |
| G-06 | T012 | pending | | | |
| G-07 | T002, T003 | pending | | | |
