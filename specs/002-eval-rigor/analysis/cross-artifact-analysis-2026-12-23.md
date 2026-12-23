# Cross-artifact analysis: spec 002 eval-rigor

> 2026-12-23 · run `analyze-002-20261223-1` · fresh session (handoff H-027) · read-only on spec.md,
> research.md, plan.md and tasks.md · repo at `main` 766c43a

## Result

**Fails the gate.** Health score **66** (the gate needs 80 or more), with **1 High** finding (the gate
needs 0). The spec is reopened to `clarify`, the earliest phase at fault: F-01 and F-06 are open choices in
spec.md that belong to the owner.

| Severity | Count | Points |
|---|---|---|
| Critical | 0 | 0 |
| High | 1 | −8 |
| Medium | 4 | −16 |
| Low | 10 | −10 |
| **Score** | | **66** |

The design itself holds up: every FR, NFR and SC has a task, every task names a requirement, tests come
before implementation in every phase, every task has a tier, the cost arithmetic of R-07 is right, and no
security or Azure rule is broken. The findings are gaps in what is written down, and each has a small fix.

## Findings

| ID | Sev | Pass | Where | Finding | Fix |
|---|---|---|---|---|---|
| F-01 | High | 3 underspecification | spec FR-008, SC-007; D-033; plan § Comparison output; research R-05; T011, T012, T020 | The "not worse" rule does not say **which subset decides**. The comparison prints an interval per subset, but acceptance and the exit code are defined on "the interval" in the singular. `all` (72 cases), `headline` (22) and "every subset" give different outcomes: on subsets of 10 to 25 cases an interval narrower than 0.03 on each side is unlikely, so "every subset" would reject almost any candidate. The spec's premise is a rule written down before the runs (Overview, US5); as written, the implementer of T011 picks it. | Owner decides the deciding subset at clarify. Record it as a decision, state it in FR-008, plan § Comparison output and R-05, and name it in T011, T012 and T020. |
| F-02 | Medium | 4 invariants | `.gitignore` lines 33–35; plan § Components; T001, T014, T015; SC-004 | `.gitignore` ignores `eval/reports/*` and re-includes only `latest-*.json` and `latest-*.md`. `git check-ignore` confirms that `eval/reports/series/.gitkeep` and `eval/reports/series/rag/series.json` are ignored. No plan line or task changes `.gitignore`, so T001's test passes while nothing can be committed, and the "committed Azure series" of SC-004 and the doctest entries that read them would be missing in CI. | Add `.gitignore` to plan § Components and to T001 (re-include `eval/reports/series/`), with a `git check-ignore` test that expects no match. |
| F-03 | Medium | 6 inconsistency | T013, T018; plan § CI/CD; `scripts/doccheck.py` lines 131–139 | `doccheck.py` fails an entry whose `chapter` file does not exist or does not contain `run` verbatim. T013 (Phase 5) adds doctest entries and tests with `make doccheck`, but names no chapter, and `docs/05-eval-rigor.md` is written in T018 (Phase 6). T013 also adds `eval-compare-stub`, which plan § CI/CD does not list, and describes `eval-series-stub` as one entry for two series (rag and agentic). | Name the chapter in T013 (create a short `docs/05-eval-rigor.md` there, extended by T018, or use `docs/03-agentic.md`), list the entry ids the same way in plan and tasks, and split the series entry in two. |
| F-04 | Medium | 6 inconsistency | research R-03, A-008; T007, T014; SC-001 | R-03 says the authoring task measures coverage "on the stub index and on the Azure index". T007 measures the stub index only; the Azure measure is in T014, which "goes back to T007's rewrite step". That return has no owner: T014 is `{sonnet/medium}` and the rewrite is `{opus/high}` work on a task already recorded as done with hashed evidence. It is not stated whether a rewritten set must still be at most 0.50 on the stub index (T007's test). The R-03 fallback (up to 6 new documents) has no task; it would change `data/corpus`, the corpus hash, the "33 documents" lines in docs/01 and docs/03, and possibly `eval/baselines.json`. | Add a task between T013 and T014 (opus/high, owner step): measure on the Azure index, rewrite until SC-001 holds, say which index criteria apply at the end, and say what the document fallback touches. Reword R-03 to match. |
| F-05 | Medium | 3 underspecification | spec US3, FR-005, FR-006; plan § Series identity and layout, § Comparison output; T008 | US3 requires "the same eval set, corpus and code". FR-006 does not refuse series that differ in model ids or in N, and nothing checks the commit. `eval_set` in a report is the label (`v1` in `eval/reports/latest-rag.json`), not a content hash, so a v2 file rewritten with the same ids (the T014 loop) compares without a refusal. The plan says every run of a series must agree on all identity fields, which include `provider` and `git_sha`; T008's refusal list leaves both out, so whether a resumed series may span two commits is open. | Decide and state: model ids in the FR-006 refusals; a content hash of the eval set in the identity; whether `git_sha` must match within a series (yes) and between series (default mode yes, `--not-worse` no, since the candidate is another commit). Align T008 and T011. |
| F-06 | Low | 2 ambiguity | spec SC-001; plan § Test strategy | "on the `chained` and `wide` cases is at most 0.50" can mean each kind or the two together. The plan checks `headline` only, so `wide` alone could be near 1.0 and still get a verdict row. | Owner picks at clarify; one more `check_eval.py` call per kind if it is "each". |
| F-07 | Low | 6 inconsistency | spec § Out of Scope | "see A-002" points at the bootstrap assumption; the corpus assumption is A-001. | Change the reference. |
| F-08 | Low | 6 inconsistency | spec A-005; research R-07, A-007 | A-005 says the plan replaces the cost guess "with a figure from the reports' token counts"; A-007 says reports do not record tokens and the estimate stands. | Reword A-005 to match A-007. |
| F-09 | Low | 6 inconsistency | spec FR-007; research R-05; plan § Subsets and kinds, § Test strategy | FR-007 allows three verdict words; R-05 adds `too few cases`. The plan lists `all` as a subset, but the SC-004 check names six subsets without it; `all` would mix `personal` into a comparison (FR-011). | Add the fourth word to FR-007 and say that the comparison prints no verdict for `all`. |
| F-10 | Low | 6 inconsistency | research A-008, R-03 | A-008 names `chained` only; the risk in R-03 and SC-001 are about `wide` as well. | Name both kinds in A-008. |
| F-11 | Low | 3 underspecification | plan § Series identity and layout, § CI/CD; T010, T013 | `--limit 10` on the v2 set keeps v1 cases only (the hard cases follow 40 v1 `test` cases), so every new subset is empty in the CI step and in the stub proof. What `series.json` and the comparison write for a subset with 0 cases is not stated, and the stub proof exercises one subset. | State the empty-subset output and test it in T008 and T011; consider `--subset headline` for one stub series. |
| F-12 | Low | 2 ambiguity | T014 tests | `jq -e '.n_runs == 5' A B` exits by the last file only. | One `jq -e` per file, or `jq -es 'all(.[]; .n_runs == 5)'`. |
| F-13 | Low | 3 underspecification | research R-03; T007 | `hops` is defined for `chained` and `wide`, not for `personal`, and the case schema requires it. | State the value for `personal`. |
| F-14 | Low | 3 underspecification | research R-08; T014, T020 | R-08 says the task checks the CLI default "with a command that prints no id"; neither task names the command. | Put the command in T014 and refer to it from T020. |
| F-15 | Low | 3 underspecification | T020; plan § Components (last row); FR-009 | If v2 is accepted, the shipped planner prompt is v2 while the results chapter and its verdict come from the v1 series; the task only says "note". Where the note goes and whether `gen_results.py` prints the planner version is open. | Say that the chapter prints the planner version of the series, and where the note lives. |

## The six passes

1. **Duplication.** None that matters. The verdict rule is stated in FR-007, R-05 and D-034 in the same words.
2. **Ambiguity.** F-06, F-12. No TODO, no placeholder, no vague adjective in a requirement.
3. **Underspecification.** F-01, F-05, F-11, F-13, F-14, F-15.
4. **Invariants and constraints.** F-02. Otherwise clean: no new secret, identity, role or network path;
   CI stays offline (T010, T013); gates fail closed (`jq -e`, exit 1 on a refusal); no new action in a
   workflow; no Azure resource, so tags, resource group and idle cost are unchanged (plan § Cost); the cost
   bound is told to the owner before the first series (T014); T021 greps the series for endpoint, tenant
   and subscription values.
5. **Coverage.** Complete in both directions.

   | Requirement | Tasks |
   |---|---|
   | FR-001 | T002, T003, T007 |
   | FR-002 | T002, T003, T006 |
   | FR-003 | T004, T005 |
   | FR-004, FR-005 | T008, T009 |
   | FR-006, FR-007 | T011, T012 |
   | FR-008 | T011, T012, T020 |
   | FR-009 | T016, T017, T018 |
   | FR-010 | T018, T019 |
   | FR-011 | T002, T003 (and T016 for the chapter) |
   | NFR-001 | T012, T021 |
   | NFR-002 | T009 (T014 for the cost bound) |
   | NFR-003 | T010, T013, T021 |
   | NFR-004 | T021 |
   | NFR-005 | T001, T021 (T003 keeps old reports valid) |
   | SC-001..SC-007 | T014 · T005, T007 · T013, T015 · T014, T015 · T016, T017 · T011 · T020 |

6. **Inconsistency.** F-03, F-04, F-07, F-08, F-09, F-10.

## Facts checked in this session

| Claim in the artefacts | Check | Result |
|---|---|---|
| v1 set has 50 lines, 40 `test` cases (25 single, 15 multi) | `wc -l`, a count by split and hops | holds; 40 + 32 = 72 cases per run, as R-07 says |
| 33 corpus documents, `TOP_K = 5` | `find data/corpus` without `_planted`; `src/hrbot/rag/retrieve.py:9` | holds |
| E-1001: vacation 12.5, sick 5, parental 0, cap 5 | `data/mock_hr/employees.json`, `src/hrbot/config.py:66` | holds |
| R-07: about 3,600 chat calls, about $4 | 72 × 2 × 5 + 2 × 72 × 4 × 5 = 3,600; $0.19 × 5 + $0.31 × 10 ≈ $4.1 | holds |
| `gen_results.py` has `--rag`, `--agentic`, `--out`, `--check`; CI and Makefile call `--check` | `scripts/gen_results.py:235`, `ci.yml:160`, `Makefile:139` | holds |
| `eval-compare-multi` is in `docs/doctest.yaml` and the command in `docs/03-agentic.md` | grep | holds (lines 54 and 192) |
| commit 5bfaa3a is the planner v2 change | `git log -1 5bfaa3a` | holds |
| `corrects` is a parameter of `stf_capture_decision` (T019) | the tool's schema | holds |
| series files can be committed | `git check-ignore -v` | **does not hold** (F-02) |
| the work is on unpushed branch `feat/002-eval-rigor-spec` (handoff H-027) | `git log` | out of date: merged to `main` by PR #14 (766c43a) |

## Next step

`/stf:spec-lifecycle clarify 2`: two questions for the owner (F-01, F-06), then the edits above in
spec.md, research.md, plan.md and tasks.md, `stf_import_tasks`, and analyze again in a fresh session.
