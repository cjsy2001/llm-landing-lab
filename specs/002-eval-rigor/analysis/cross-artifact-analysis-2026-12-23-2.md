# Cross-artifact analysis: spec 002 eval-rigor, second pass

> 2026-12-23 · run `analyze-002-20261223-2` · fresh session (handoff H-029) · read-only on spec.md,
> research.md, plan.md and tasks.md · branch `fix/002-analyze-findings` at 2fef420 (one commit ahead of
> `main` 766c43a, not pushed) · first pass: `cross-artifact-analysis-2026-12-23.md` (health 66, 1 High)

## Result

**Passes the gate.** Health score **90** (the gate needs 80 or more), with **0 High** findings.

| Severity | Count | Points |
|---|---|---|
| Critical | 0 | 0 |
| High | 0 | 0 |
| Medium | 1 | −4 |
| Low | 6 | −6 |
| **Score** | | **90** |

All fifteen findings of the first pass are closed in every artefact they named, and the fixes agree with
each other: FR-005 with plan § Series identity and T008, FR-006 with plan § Comparison output and T011's
refusal list, the six doctest entry ids in plan § CI/CD with T013 and T018. The seven new findings are
gaps a task can close while it is being done; none needs an owner decision or a reopened phase. Each one
names the task that should close it and record the fact in `verification.md`, because plan.md and
research.md are frozen.

## New findings

| ID | Sev | Pass | Where | Finding | Close it in |
|---|---|---|---|---|---|
| G-01 | Medium | 6 inconsistency | research R-04; plan § Series identity and layout; T009, T013, T018, T020, T021; SC-005 | A run file that does not match the series identity "is an error, never overwritten", and `git_sha` is part of the identity. The doctest entries `eval-series-stub-rag` and `eval-series-stub-agentic` (T013) and T009's own test write stub series under fixed names in `eval/reports/stub/series/`, which git ignores and nothing cleans. `scripts/doccheck.py` runs each entry from the repository root. So the second `make doccheck` on one machine after any new commit meets run files of the earlier commit and fails. `make doccheck` is the test of T013, T018, T020 and T021 and the check of SC-005, and each of those tasks follows at least one commit. CI is not affected (fresh checkout). | T009: decide how a stale stub series is replaced (for example a `--fresh` option that is allowed for the stub provider only, so an Azure series is still never overwritten) and test it in T008's file; T013: use it in the two doctest commands. |
| G-02 | Low | 3 underspecification | research R-04; T009; NFR-005; `src/hrbot/eval/report.py` `write_report` | `write_report` copies every report to `latest-<mode>.json` and `.md` in its output folder. Whether a series run writes `latest-*` is not stated. If the series loop writes to `eval/reports/`, an Azure series overwrites the committed reports of spec 001, which NFR-005 forbids; T021 would find it only at the end. | T009: a series run writes `run-NN.*` and the summary only; add that to T008's tests. |
| G-03 | Low | 6 inconsistency | T018, T019 | T019's test needs the decision id in `docs/05-eval-rigor.md`, but T019's plan only captures the decision, and T018 writes the chapter before the id exists. | T019: add the id to the chapter and run `make doccheck`. |
| G-04 | Low | 6 inconsistency | research R-03; T007 | R-03 calls the stub share "an aid for writing the cases, not a criterion of the spec", but T007's test requires at most 0.50 on the stub index for each kind. R-03 also says new documents are added "by the task that finds it, after the owner agrees"; T007 says "stop and report" and has no `owner:` step, while T022 has one. | T007: if the stub share cannot reach 0.50 with the 33 documents, record the share reached and the reason in verification.md and leave the document decision to T022. |
| G-05 | Low | 3 underspecification | T020; T022; `src/hrbot/eval/runner.py` `git_sha` | `git_sha` is `git rev-parse HEAD` and does not see uncommitted changes. T014 asks for a clean working tree; T020 does not say that `planner_v2.md` is committed before its series runs, so the series could carry the baseline's commit with `planner=v2`. It is also not said how the `agentic-planner-v2` series reaches the feature branch when the scratch branch is dropped (its `git_sha` then names a commit outside `main`). | T020: commit the prompt on the scratch branch, run on a clean tree, then bring the series folder and the comparison JSON to the feature branch; say in docs/05 that the series' commit is the scratch commit. |
| G-06 | Low | 6 inconsistency | spec FR-005, FR-006; plan § Series identity and layout, § Comparison output; T008, T011 | `params` is an identity field inside a series (plan, R-04, T008) but is not in FR-005's list and is not compared between two series (FR-006, plan, T011). Today it holds only `temperature: default`, so nothing can go wrong yet. | T012: record in verification.md that `params` is checked within a series and not between series; no code beyond that. |
| G-07 | Low | 3 underspecification | plan § Subsets and kinds; T002, T003; `src/hrbot/eval/metrics.py` | The plan says `multi` is "kind `multi` only" but gives no such rule for `single`. Today `single` is `hops <= 1`, and a `personal` case with one source has `hops` 1 (R-03), so it would be counted in `single` and mixed into that verdict row, against FR-011. T002 tests the rule for `multi` only. | T002: add a test that `single` holds only kind `single`; T003 follows. |

## The first pass's findings

| ID | Was | Status | Where it is closed |
|---|---|---|---|
| F-01 | High | closed | D-035; FR-008; plan § Comparison output; R-05 "Rows"; T011, T012, T020 all name the `all` row |
| F-02 | Medium | closed | plan § Components (`.gitignore`); R-06; T001 with three `git check-ignore` tests; rechecked in a scratch repository (below) |
| F-03 | Medium | closed | T013 creates `docs/05-eval-rigor.md`; plan § CI/CD, T013 and T018 list the same six entry ids, three each |
| F-04 | Medium | closed | T022 (opus/high, owner step, before T014) owns the Azure measure, the rewrite and the document fallback; T014 changes no case and reopens T022 on a failed check; R-03 reworded (rest: G-04) |
| F-05 | Medium | closed | FR-005, FR-006; `eval_set_sha256`; plan § Series identity and § Comparison output; T008 (one test per identity field, resume across a commit), T011 (rest: G-06) |
| F-06 | Low | closed | D-036; SC-001; plan § Test strategy; T014 and T022 check each kind |
| F-07 | Low | closed | Out of Scope points to A-001 |
| F-08 | Low | closed | A-005 matches A-007 |
| F-09 | Low | closed | FR-007 has the fourth word and no `all` row; plan and R-05 agree |
| F-10 | Low | closed | A-008 names both kinds |
| F-11 | Low | closed | empty subset left out (plan, R-05); T008 and T011 test it; plan § Test strategy says what the stub runs do not cover |
| F-12 | Low | closed | T014 has one `jq -e` per file |
| F-13 | Low | closed | R-03 and T005: `hops` of a `personal` case is its number of sources |
| F-14 | Low | closed | `az account show --query name -o tsv` in T022 and T014; T020 refers to T014 |
| F-15 | Low | closed | plan § Components (last row, `gen_results.py`); T016 tests the printed prompt versions; T020 says where the note goes |

## The six passes

1. **Duplication.** None that matters. The verdict rule, the rows and the "not worse" rule are stated in
   spec, R-05 and plan in the same terms.
2. **Ambiguity.** No TODO, no placeholder, no clarification marker, no vague adjective in a requirement.
3. **Underspecification.** G-02, G-05, G-07.
4. **Invariants and constraints.** Clean. No new secret, identity, role or network path; no Azure resource,
   so tags, resource group and idle cost do not change; CI stays offline (T010, T013); gates fail closed
   (exit 1 on a refusal, an invalid file or a rejected candidate, also when `all` has fewer than 8 cases);
   no new workflow action; the subscription name is checked and written to no file (R-08, T022, T014); the
   cost bound is told to the owner before the first series; T021 greps the series for endpoint, tenant
   and subscription values. Every task has a `{tier/effort}`; tests come before implementation in every
   phase; phases are in the required order.
5. **Coverage.** Complete in both directions.

   | Requirement | Tasks |
   |---|---|
   | FR-001 | T002, T003, T007, T022 |
   | FR-002 | T002, T003, T006, T022 |
   | FR-003 | T004, T005 |
   | FR-004 | T008, T009 |
   | FR-005 | T003, T008, T009 |
   | FR-006, FR-007 | T011, T012 |
   | FR-008 | T011, T012, T020 |
   | FR-009 | T016, T017, T018 |
   | FR-010 | T018, T019 |
   | FR-011 | T002, T003 (T016 for the chapter) |
   | NFR-001 | T012, T021 |
   | NFR-002 | T009 |
   | NFR-003 | T010, T013, T021 |
   | NFR-004 | T021 |
   | NFR-005 | T001, T021 |
   | SC-001..SC-007 | T022, T014 · T005, T007 · T013, T015 · T001, T014, T015 · T016, T017 · T011 · T020 |

6. **Inconsistency.** G-01, G-03, G-04, G-06.

## Points the handoff asked about

- **FR-006 against plan § Comparison output and T011.** Same refusals in all three: eval set label and
  hash, corpus hash, provider, models, judge prompt version, `n_runs`, case ids, unreadable or invalid file;
  commits refused in the default mode only. No contradiction.
- **FR-005 against T008.** T008 has one refusal test per identity field of the plan, case ids, and a
  resume on another commit. No contradiction (`params`: G-06).
- **T022 against T007 and T014.** After T022 the criteria on the set are `check_data.py` and SC-001 on the
  Azure index; the stub share is information. T014 changes no case. The corpus fallback is T022's, with
  the owner's go (G-04 for the wording in T007).
- **Doctest ids.** The same six in plan § CI/CD, T013 (three) and T018 (three).
- **`--limit 10` on the stub.** The first 10 `test` cases of v1 all have `hops` 1, so the stub comparison
  prints one row, `single`, with a verdict. The hard subsets, the empty subset and `too few cases` are
  covered by fixtures only, as plan § Test strategy says. Accepted as written.

## Facts checked in this session

| Claim | Check | Result |
|---|---|---|
| phase `analyze`, gate set, 22 tasks pending, no drift | `stf_status 2`, `stf_verify 2` | holds |
| D-035 and D-036 are recorded for spec 002 | `.stf/export/decisions.json` | holds |
| the branch is one commit ahead of `main`, clean | `git log main..HEAD`, `git status` | holds (only `.stf/export` of this run is modified) |
| `!eval/reports/series/` makes the series committable and keeps the stub series ignored | `git check-ignore -q` in a scratch repository with the four lines | holds: `series/rag/series.json`, `series/.gitkeep` and `series/rag/run-01.md` not ignored; `stub/series/ci/series.json` ignored |
| `.gitignore` has the three lines of R-06 | lines 33 to 35 | holds |
| a report has `git_sha`, `models`, `prompt_versions` (answer, judge, planner), `corpus_hash`, `eval_set`, `params` | `eval/reports/latest-agentic.json` | holds; `params` is `{temperature: default}` |
| `git_sha` is HEAD only | `src/hrbot/eval/runner.py` lines 141 to 157 | holds (G-05) |
| `write_report` also writes `latest-<mode>` | `src/hrbot/eval/report.py` lines 114 to 127 | holds (G-02) |
| `single` is `hops <= 1` today | `src/hrbot/eval/metrics.py` line 71 | holds (G-07) |
| v1: 50 lines, 40 `test`, 25 single; the first 10 `test` cases are single | a count over `eval/sets/v1.jsonl` | holds |
| doccheck runs each command from the repository root | `scripts/doccheck.py` line 232 | holds (G-01) |
| `make ingest`, `EVAL_SET`, `LIMIT`, `MODE` exist in the Makefile | `Makefile` lines 44 to 56 | holds |

## Next step

`/stf:implement 2`, starting with T001. G-01 to G-07 go with the tasks named in the table.
