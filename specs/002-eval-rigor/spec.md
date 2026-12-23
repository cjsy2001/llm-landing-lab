# Eval Rigor: a comparison of rag and agentic that survives a rerun

> seq: 002 · eval-rigor · status: draft · 2026-12-23

## Overview

**Problem.** Spec 001 ends with a claim it cannot support. Its SC-004 says `mode=agentic` scores higher
answer correctness than `mode=rag` on the multi-hop subset. The committed pair of Azure reports shows that
(0.940 against 0.917 on 15 cases), an immediate repeat on the same commit showed the opposite (0.903 against
0.937), and a third agentic run on 2026-12-22 scored 0.904 (decision D-027 of spec 001). Two causes are known:

1. **The set is too easy.** Single-pass retrieval already finds an expected source for every multi-hop case
   (retrieval hit rate 1.000 on the 33-document corpus), so the agent loop has nothing to add.
2. **One run is one sample.** The model's temperature cannot be set (A-031 of spec 001) and the judge is a
   model too, so a score moves by a few hundredths between runs. A gap of 0.02 on 15 cases is inside that
   movement, and a gate on one pair of reports can fail on a rerun of the same code.

A side effect: no prompt change can be judged. Planner prompt v2 (a wording fix) was dropped on 2026-12-22
because its single run fell on the wrong side of the same noise.

**Who it is for.** A reader of the lab who asks "does the agent loop help, and how do you know?", and the
owner, who needs a way to accept or reject a prompt or pipeline change on evidence.

**What "portfolio-ready" means here.** The results chapter states one of three verdicts for agentic against
rag (better, no difference shown, worse), the verdict is computed from several runs by a rule written down
before the runs, a command reproduces it from the committed reports, and the chapter says so plainly when
the verdict is "no difference shown". An honest null result is a valid outcome of this spec.

## User Scenarios

- **US1 Hard set (P1).** Given the corpus of spec 001, when the owner runs the eval on the new `hard` subset
  in `mode=rag`, then a stated share of the cases cannot be answered from one retrieval pass, and a command
  proves that from the report. Demonstrable alone: `make eval` on the stub writes a report with the `hard`
  subset and the coverage figure.
- **US2 Series of runs (P1).** Given a mode and a number of runs N, when the owner runs one command, then N
  reports are written and one series summary gives, per subset, the mean, the spread between runs and the
  per-case mean. Demonstrable alone on the stub (spread 0).
- **US3 Verdict (P1).** Given a rag series and an agentic series on the same eval set, corpus and code, when
  the owner runs the comparison, then it prints the paired difference per subset with an interval and one
  verdict word per subset, and the same input always gives the same output. Demonstrable alone on fixture
  series in tests.
- **US4 Results a reader can check (P2).** Given the committed Azure series, when a reader runs
  `make doccheck`, then the results chapter is regenerated and compared, and the chapter's verdict is the
  one the comparison computes. The single-pair claim of spec 001 is replaced.
- **US5 Judging a change (P3).** Given a candidate change (planner prompt v2) and a baseline series of the
  same mode, when the owner runs the comparison in "not worse" mode, then the change is accepted or rejected
  by a margin written down before the runs.

## Functional Requirements

- **FR-001** The eval set MUST gain a versioned `hard` subset of multi-document questions in three labelled
  kinds: `chained` (the second fact can only be searched for once the first is known), `wide` (three or
  more documents are needed) and `personal` (a policy fact combined with the caller's own leave balance).
- **FR-002** Every `hard` case MUST name all the sources its answer needs, and the eval MUST report
  **full-source coverage**: the share of cases in which single-pass retrieval returned every named source.
- **FR-003** A data check MUST fail when a `hard` case names a source that is not in the corpus, has fewer
  sources than its kind requires, or repeats the id or question of another case.
- **FR-004** The eval command MUST run a series: N runs of one mode in one invocation, each writing a
  report of the existing schema, plus one series summary (JSON and Markdown).
- **FR-005** The series summary MUST record, per subset and metric, the mean over runs, the minimum, the
  maximum and the standard deviation between runs, the per-case mean, and the identity of the series: mode,
  provider, model ids, prompt versions, corpus hash, eval set version and content hash, commit and N. Every
  run of a series MUST have the same identity; a series MUST NOT span two commits.
- **FR-006** The comparison MUST refuse two series that differ in eval set version or content hash, corpus
  hash, provider, model ids, judge prompt version, N or the set of case ids, and MUST fail closed on an
  unreadable or invalid summary. When it compares the two modes it MUST also refuse two series of different
  commits; in "not worse" mode the commits may differ, because the candidate is a code change.
- **FR-007** The comparison MUST compute, per subset, the paired difference of per-case mean correctness
  (agentic minus rag) with a 95 % interval from a seeded resampling of cases, and MUST print one verdict per
  subset: `better` (the interval is above 0), `worse` (below 0), `no difference shown` (it contains 0) or
  `too few cases` (the subset has fewer than 8 cases; no interval). The subsets of this comparison are
  `single`, `multi`, `chained`, `wide`, `headline` and `personal`; `all` is not one of them, because it
  would mix `personal` cases into a comparison of retrieval strategies (FR-011).
- **FR-008** The comparison MUST have a "not worse" mode for two series of the same mode: the candidate is
  accepted when the lower end of the interval of (candidate minus baseline) on the `all` subset is above
  minus a margin given on the command line. The lab's margin is 0.03. The other subsets are printed for
  information and do not change the outcome (D-035).
- **FR-009** The results chapter MUST be generated from the committed series summaries and MUST state the
  verdict per subset, N, the spread between runs, the full-source coverage and the rule; `make doccheck`
  MUST fail when the chapter differs from what the generator writes.
- **FR-010** The single-pair `--compare` gate of spec 001 MUST be removed from `docs/doctest.yaml` and from
  the docs, replaced by the series comparison, with the change recorded as a decision that supersedes how
  SC-004 of spec 001 is checked.
- **FR-011** `personal` cases MUST be reported as their own row and MUST NOT be part of the headline
  comparison of retrieval strategies, because `mode=rag` has no balance tool.

## Non-Functional Requirements

- **NFR-001 Determinism.** Series summary, comparison and results chapter depend only on their input files;
  resampling uses a fixed seed that is recorded in the output. Standard library only for the gate scripts.
- **NFR-002 Cost.** The plan states the expected number of model calls and the cost of the Azure series
  before any is run, and the series command has a required N with no default above 1.
- **NFR-003 CI stays offline.** CI runs the series and comparison on the stub provider and on committed
  files only. No CI job calls Azure OpenAI.
- **NFR-004 Security.** No new secret, identity or network path. The rules of spec 001 hold: gates fail
  closed, no endpoint, tenant or subscription value in reports, docs or the plane.
- **NFR-005 Compatibility.** Existing single-run reports stay valid; `eval/sets/v1.jsonl` and the reports
  of spec 001 are not rewritten, so the tags `stage-1` to `stage-3` still pass their own checks.

## Success Criteria

- **SC-001** On the Azure index, full-source coverage of `mode=rag` is at most 0.50 on the `chained` cases
  and at most 0.50 on the `wide` cases, each shown by the report and checked by its own call of
  `scripts/check_eval.py` (D-036).
- **SC-002** The `hard` subset has at least 30 `test` cases, at least 8 of each kind; `scripts/check_data.py`
  exits 0.
- **SC-003** Running the comparison twice on the committed series gives byte-identical output (`cmp` exits 0).
- **SC-004** The committed Azure series exist for both modes with N = 5 runs per mode, and the
  comparison command exits 0 and prints one verdict per subset.
- **SC-005** `make doccheck` exits 0, and exits 1 when the verdict word in `docs/04-results.md` is changed
  by hand.
- **SC-006** The unit tests for the comparison cover the four verdict words, the "not worse" mode and every
  refusal of FR-006; `uv run pytest -q` passes.
- **SC-007** Planner prompt v2 has a recorded outcome (accepted or rejected) from the "not worse" mode.

## Key Entities

- **EvalCase** (extended): adds `kind` (`single`, `multi`, `chained`, `wide`, `personal`) and keeps
  `expected_sources` as the full list of needed sources.
- **SeriesSummary**: identity of the series, N, per-subset statistics, per-case means, paths of its runs.
- **Comparison**: two series identities, seed, per-subset difference, interval and verdict.

## Out of Scope

- Changing the agent loop, retrieval or prompts to make agentic win. Only planner prompt v2 is evaluated.
- A new judge, human labelling, or a second model.
- Growing the corpus beyond what the new cases need (see A-001).
- Latency comparisons beyond the existing p95 figures.

## Assumptions

- **A-001** The `hard` cases can be written against the existing 33 documents; a few new synthetic documents
  may be added if the `wide` kind needs them, and the corpus hash then changes for every series alike.
- **A-002** A seeded percentile bootstrap over cases, paired by case id, is an adequate interval for sets of
  30 to 70 cases; the plan cites a source for the method.
- **A-003** Run-to-run variation of the judge is part of the measured spread; each run is judged once.
- **A-004** The Azure deployment of spec 001 is still up and the owner's login can call it.
- **A-005** The cost of one Azure run of about 70 cases is of the order of cents, as in spec 001. The plan
  gives an estimate from the prices and the token counts of the traces in the docs; reports do not record
  tokens, so it stays an estimate (A-007 in research.md).
- **A-006** `personal` cases use the mock employees of spec 001 and the caller identity the eval already sets.

## Open Questions

- **Q-001** Resolved: an Azure series has 5 runs per mode (see Clarifications).
- **Q-002** Resolved: the spec ends with the verdict the data gives, stated in the results chapter.
- **Q-003** Resolved: the "not worse" margin is 0.03 of mean correctness.
- **Q-004** Resolved: "not worse" is decided on the `all` subset (D-035).
- **Q-005** Resolved: SC-001 holds for `chained` and for `wide` each (D-036).

## Clarifications

### Session 2026-12-23

- Q: How many runs per mode make an Azure series: 3, 5 or 10? → A: 5 runs per mode (source: user)
- Q: If the verdict is "no difference shown" or "worse", does the spec end there or must work on the agent
  continue? → A: Stop and state it; improving the agent would be a later spec (source: user)
- Q: What margin makes a prompt change "not worse"? → A: 0.03 of mean correctness (source: user)

### Session 2026-12-23, after the analysis

The analyze pass of 2026-12-23 failed (health 66, 1 High; `analysis/cross-artifact-analysis-2026-12-23.md`)
and the spec was reopened to clarify. FR-005, FR-006, FR-007, FR-008, SC-001, SC-006, A-005 and the A-001
reference under Out of Scope were changed for findings F-01, F-05, F-06, F-07, F-08 and F-09.

- Q: Which subset decides the "not worse" rule: `all`, `headline` or every subset? → A: `all` (source: user)
- Q: Does SC-001 hold for `chained` and `wide` each, or for the two together? → A: each (source: user)
