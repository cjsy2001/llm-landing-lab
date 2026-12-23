# Plan: Eval Rigor

> seq: 002 · eval-rigor · phase: plan · 2026-12-23 · inputs: spec.md, research.md (R-01..R-08),
> D-031 (5 runs), D-032 (the verdict stands), D-033 (margin 0.03)
>
> This file and research.md are frozen once the plan phase is complete. A fact found later goes to
> `specs/002-eval-rigor/verification.md`.

## Summary

The eval gets a second set with 32 hard cases, a per-case measure of whether one retrieval pass found every
needed document, a command that runs a mode N times, and a script that turns two series into a verdict per
subset by a seeded paired bootstrap. The results chapter is generated from the committed Azure series and
states the verdict the data gives. No Azure resource, identity or workflow permission changes.

## Architecture <!-- Source: spec.md#FR-001..FR-011 -->

```mermaid
flowchart LR
  set["eval/sets/v2.jsonl<br/>v1 cases + 32 hard cases"] --> run["hrbot eval --runs N --series NAME"]
  run --> runs["series/NAME/run-01..N.json"]
  runs --> sum["series.py<br/>series.json + series.md"]
  sum --> cmp["scripts/eval_compare.py<br/>paired bootstrap, seed"]
  cmp --> cj["series/compare-*.json"]
  cj --> gen["scripts/gen_results.py"]
  sum --> gen
  gen --> doc["docs/04-results.md"]
  doc --> chk["make doccheck<br/>gen_results --check"]
```

## Components

| Path | Change | Requirement |
|---|---|---|
| `eval/sets/v2.jsonl` | new: the 50 v1 lines, then `HC-001`…`HC-032` with `kind` | FR-001, SC-002 |
| `scripts/check_data.py` | new check for v2: kinds, source counts per kind, unique ids and questions, sources exist, v1 lines identical to `v1.jsonl` | FR-003 |
| `src/hrbot/eval/runner.py` | `EvalCase.kind` (optional key), `--subset` values `chained`, `wide`, `personal`, `headline`; per-case `full_coverage`; series loop with resume | FR-001, FR-002, FR-004 |
| `src/hrbot/eval/metrics.py`, `report.py` | `full_coverage()`; subsets `chained`, `wide`, `personal`, `headline` (chained and wide) in `counts` and `metrics`; `full_source_coverage` per subset | FR-002, FR-011 |
| `src/hrbot/eval/series.py` | new, standard library only: series identity, statistics per subset and metric, per-case means, JSON and Markdown | FR-005 |
| `src/hrbot/cli.py`, `Makefile` | `--runs`, `--series`, `--coverage-only`; `make eval-series MODE= RUNS= SERIES=` | FR-004, NFR-002 |
| `scripts/eval_compare.py` | new, standard library only: refusals, paired bootstrap, verdicts, `--not-worse MARGIN`, `--json OUT` | FR-006, FR-007, FR-008 |
| `scripts/check_eval.py` | new keys optional; `--max-full-coverage X` with `--subset`; `--compare` and `--metric` stay for old reports | SC-001, NFR-005 |
| `scripts/gen_results.py` | reads the two series summaries and the comparison JSON; `--check` unchanged in meaning | FR-009 |
| `docs/04-results.md`, `docs/05-eval-rigor.md`, `docs/03-agentic.md`, `README.md`, `docs/doctest.yaml` | generated results; new method chapter; caveat replaced; commands | FR-009, FR-010 |
| `eval/reports/series/{rag,agentic,agentic-planner-v2}/`, `compare-modes.json`, `compare-planner-v2.json` | committed Azure series and comparisons | SC-004, SC-007 |
| `src/hrbot/agent/prompts/planner_v2.md`, `planner.py` | only if the "not worse" check accepts it | US5, SC-007 |

### Subsets and kinds

A case's kind is its `kind` key, or `single` / `multi` from `hops` when the key is absent. Subsets:
`all`, `single`, `multi` (kind `multi` only, so the v1 meaning is kept), `chained`, `wide`, `personal`,
and `headline` = `chained` plus `wide`. `personal` is never part of `headline` (FR-011).

### Series identity and layout

`series.json`: `name`, `mode`, `provider`, `models`, `prompt_versions`, `corpus_hash`, `eval_set`,
`git_sha`, `params`, `n_runs`, `runs` (file names and run ids), `case_ids`, `subsets` (per subset and
metric: `mean`, `min`, `max`, `stdev` over the run values; `stdev` is the sample standard deviation and is
0 for N = 1), `cases` (per case: `kind`, mean `correctness`, mean `groundedness`, `full_coverage`). Every
run of a series must have the same identity fields; a mismatch is an error.

Layout: `eval/reports/series/<NAME>/` for Azure, `eval/reports/stub/series/<NAME>/` for the stub.

### Comparison output

`eval_compare.py A B` prints, per subset: number of cases, mean of A, mean of B, difference, interval,
verdict. It refuses (exit 1) two series that differ in `eval_set`, `corpus_hash`, `provider`, judge prompt
version or `case_ids`, and any unreadable or invalid file. In the default mode A is rag and B is agentic,
and differing modes are required; in `--not-worse` mode the two modes must be equal and the exit code is 1
when the candidate is rejected. `--json OUT` writes the same numbers with `seed` and `resamples`. Rule,
seed and reproducibility: research.md R-05.

## Azure resources <!-- Source: spec.md#NFR-004 -->

None added or changed. The series call the existing Azure OpenAI deployments `chat` and `embed` with the
owner's Entra login (R-08).

## Cost <!-- Source: spec.md#NFR-002 -->

Idle cost is unchanged. One-time model usage for three series of 5 runs: about 3,600 chat calls, about $4,
upper bound $10 (R-07, A-007). The owner is told the bound before the first Azure series.

## Security controls <!-- Source: spec.md#NFR-003, spec.md#NFR-004, .claude/rules/security.md -->

- No secret, identity, role or network change. CI calls no model: series and comparison run on the stub
  and on committed files.
- Gate scripts fail closed: an unreadable or invalid input exits 1; a refused comparison exits 1.
- Reports and summaries hold no endpoint, tenant or subscription value; a test asserts that a series
  summary has only the listed keys. gitleaks runs on every commit as before.
- New workflow steps use no new action; `scripts/check_workflows.sh` stays green.

## Test strategy <!-- Source: spec.md#SC-001..SC-007 -->

| Criterion | Check |
|---|---|
| SC-001 | `uv run python scripts/check_eval.py --subset headline --max-full-coverage 0.50 eval/reports/series/rag/run-01.json` exits 0 |
| SC-002 | `uv run python scripts/check_data.py` exits 0; its tests reject a missing source, too few sources for a kind, a repeated id or question, and a changed v1 line |
| SC-003 | `eval_compare.py` run twice with `--json`, then `cmp` exits 0 |
| SC-004 | `uv run python scripts/eval_compare.py eval/reports/series/rag/series.json eval/reports/series/agentic/series.json` exits 0 and prints a verdict for `single`, `multi`, `chained`, `wide`, `headline`, `personal` |
| SC-005 | `make doccheck` exits 0; with the verdict word edited in a copy of the chapter, `gen_results.py --check` exits 1 |
| SC-006 | `uv run pytest tests/unit/test_eval_compare.py tests/unit/test_series.py -q`; `uv run pytest -q` |
| SC-007 | `eval_compare.py --not-worse 0.03 eval/reports/series/agentic/series.json eval/reports/series/agentic-planner-v2/series.json`; the exit code and output are recorded in `docs/05-eval-rigor.md` and as a decision |

Unit tests use small fixture series written by the tests. The stub gives identical runs, so a stub series
has spread 0 and is used for schema and plumbing only.

## CI/CD <!-- Source: spec.md#NFR-003, spec.md#FR-010 -->

- `smoke-eval` job: after the existing 10-case run, `uv run hrbot eval --mode rag --set eval/sets/v2.jsonl
  --runs 2 --series ci --limit 10` on the stub and a schema check of the summary.
- `doccheck` job: unchanged commands; `docs/doctest.yaml` drops `eval-compare-multi` and gains
  `eval-series-stub`, `eval-compare-modes` and `eval-coverage-headline`.
- `stages.yml` is unchanged: the three tags keep their own scripts and reports.

## Phases <!-- Source: spec.md#US1..US5 -->

1. **Setup**: branch, `verification.md` stub.
2. **Foundational**: `kind`, subsets and `full_coverage` in the runner, metrics, report and `check_eval.py`.
3. **US1 Hard set**: `check_data.py` rules, the 32 cases, coverage measured on stub and Azure index.
4. **US2 Series**: `series.py`, `--runs`/`--series`, `make eval-series`, CI smoke step.
5. **US3 Verdict**: `eval_compare.py` with tests.
6. **US4 Results**: the Azure rag and agentic series, comparison, `gen_results.py`, chapters, doctest, the
   decision that replaces how SC-004 of spec 001 is checked.
7. **US5 Judging a change**: planner v2 series, "not worse" outcome recorded, prompt kept or dropped.
8. **Polish**: README, full gates, review.

One pull request for phases 1 to 5 (no Azure call), one for phases 6 to 8.

## Coverage check

| Requirement | Plan section |
|---|---|
| FR-001, FR-003 | Components (`v2.jsonl`, `check_data.py`), Subsets and kinds |
| FR-002 | Components (`metrics.py`), research R-02 |
| FR-004, FR-005 | Series identity and layout |
| FR-006, FR-007, FR-008 | Comparison output, research R-05 |
| FR-009, FR-010 | Components (`gen_results.py`, docs, doctest), CI/CD |
| FR-011 | Subsets and kinds |
| NFR-001 | Comparison output, research R-05 |
| NFR-002 | Cost |
| NFR-003, NFR-004 | Security controls, CI/CD |
| NFR-005 | Components (`check_eval.py`), CI/CD (`stages.yml`) |
