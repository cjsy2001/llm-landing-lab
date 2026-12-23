# Tasks: Eval Rigor

> seq: 002 · eval-rigor · from plan.md and research.md · 2026-12-23
>
> plan.md and research.md are frozen: a fact found during a task goes to `specs/002-eval-rigor/verification.md`.
> A plan line that starts with `owner:` needs the repo owner (Azure login, pushes, merges). No task calls
> Azure OpenAI before T014. Merge points: one pull request after Phase 5, one after Phase 8.

## Phase 1: Setup

- [ ] T001 Create specs/002-eval-rigor/verification.md and the series folders (NFR-005) {haiku/low}
  - objective: a place for facts found during the tasks, and the report layout of plan.md § Series identity and layout
  - plan: write verification.md with an empty table (id, task, status, date, source, result); add `eval/reports/series/.gitkeep`; check whether `eval/reports/stub/` is ignored by git and write the answer to verification.md
  - tests: `test -f specs/002-eval-rigor/verification.md && test -f eval/reports/series/.gitkeep` exits 0

## Phase 2: Foundational

- [ ] T002 Write tests for case kinds, the new subsets and full-source coverage in tests/unit/test_eval.py (FR-001, FR-002, FR-011) {sonnet/medium}
  - objective: fix the behaviour of plan.md § Subsets and kinds and research.md R-02 before the code changes
  - plan: tests for: `kind` read from a case line and derived from `hops` when absent; an unknown kind is an error; `full_coverage` true only when every expected source is among the first retrieval's passages; subsets `chained`, `wide`, `personal`, `headline` in counts and metrics; `multi` holds only derived `multi` cases; `personal` is not in `headline`; a v1 report without the new keys still passes `check_eval.py --schema-only`; `--max-full-coverage` passes and fails
  - tests: `uv run pytest tests/unit/test_eval.py -q` fails on the new tests only
- [ ] T003 Implement kinds, subsets and full-source coverage in src/hrbot/eval/runner.py, metrics.py, report.py and scripts/check_eval.py (FR-001, FR-002, FR-011) {sonnet/high}
  - objective: every new report carries `kind` and `full_coverage` per case and the new subsets, and old reports stay valid (NFR-005)
  - plan: `EvalCase.kind`; `--subset` choices in cli.py; one retrieval of the question for coverage in both modes (reuse the rag retrieval function; no chat call); `summarize` with the new subsets and `full_source_coverage`; Markdown report rows; in check_eval.py the new keys are optional and `--max-full-coverage X` is checked on `--subset`
  - tests: `uv run pytest -q` passes; `uv run python scripts/check_eval.py --schema-only eval/reports/latest-rag.json` exits 0; `make eval MODE=rag LIMIT=10` exits 0

## Phase 3: US1 Hard set

- [ ] T004 [US1] Write tests for the v2 eval set rules in the existing tests of scripts/check_data.py (FR-003) {sonnet/medium}
  - objective: the data check rejects a broken hard case before any case is written
  - plan: find the test file that covers check_data.py (or create tests/unit/test_check_data.py); cases on temp files: a source not in the corpus, a `chained` case with one source, a `wide` case with two sources, a `personal` case with no source, a repeated id, a repeated question, an unknown kind, a v1 line that differs from v1.jsonl, fewer than 8 test cases of a kind, fewer than 30 hard test cases
  - tests: `uv run pytest tests/unit -q -k check_data` fails on the new tests only
- [ ] T005 [US1] Implement the v2 checks in scripts/check_data.py (FR-003, SC-002) {sonnet/medium}
  - objective: `check_data.py` validates eval/sets/v2.jsonl when the file exists and keeps every v1 check
  - plan: `check_eval_v2`: the first 50 lines equal v1.jsonl byte for byte; hard cases have `kind` in chained, wide, personal; sources at least 2 (chained), 3 (wide), 1 (personal), all in the corpus and not under `_planted`; ids `HC-NNN` unique; questions unique across the file; at least 30 hard `test` cases and 8 per kind
  - tests: `uv run pytest tests/unit -q -k check_data` passes; `uv run python scripts/check_data.py` exits 0
- [ ] T006 [US1] Add a coverage-only eval run to src/hrbot/cli.py and src/hrbot/eval/runner.py (FR-002) {sonnet/medium}
  - objective: coverage of a whole set can be measured without a chat or judge call, so cases can be written against it (research.md R-03)
  - plan: test first in tests/unit/test_eval.py; `hrbot eval --coverage-only --set F [--subset S]` embeds each question, retrieves once, prints `id kind full_coverage` per case and the share per subset, writes no report, exits 0
  - tests: `uv run pytest tests/unit/test_eval.py -q` passes; `uv run hrbot eval --coverage-only --mode rag --set eval/sets/v1.jsonl` prints a share for `multi`
- [ ] T007 [US1] Write the 32 hard cases in eval/sets/v2.jsonl (FR-001, SC-002) {opus/high}
  - objective: 12 chained, 10 wide and 10 personal cases whose answers are fully determined by the corpus and the mock employee data
  - plan: read every document under data/corpus (not `_planted`) and data/mock_hr/employees.json; write each case with question, expected_answer, expected_sources (all needed documents), hops, split `test`, kind; personal cases are for employee E-1001; check every expected answer against the quoted source lines and keep a table of case id, sources and the quoted facts in verification.md; measure with `--coverage-only` on the stub index and rewrite cases whose kind is chained or wide until the stub share is at most 0.50; if that needs new documents, stop and report (research.md R-03 fallback)
  - tests: `uv run python scripts/check_data.py` exits 0; `uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset headline` prints a share of at most 0.50 on the stub index

## Phase 4: US2 Series of runs

- [ ] T008 [US2] Write tests for the series summary in tests/unit/test_series.py (FR-004, FR-005) {sonnet/medium}
  - objective: fix the summary of plan.md § Series identity and layout
  - plan: fixture run reports written by the test; tests for: mean, min, max and sample standard deviation per subset and metric; stdev 0 for one run; per-case means; identity fields copied; runs that differ in mode, eval set, corpus hash, prompt versions, models or case ids are refused; the summary has only the listed keys; Markdown has one row per subset; resume keeps a matching run file and refuses a non-matching one
  - tests: `uv run pytest tests/unit/test_series.py -q` fails because `hrbot.eval.series` does not exist
- [ ] T009 [US2] Implement src/hrbot/eval/series.py and the --runs and --series options (FR-004, FR-005, NFR-002) {sonnet/high}
  - objective: one command runs a mode N times and writes the runs and the summary
  - plan: series.py with standard library imports only; cli.py: `--runs N` (no default) requires `--series NAME` (letters, digits, hyphen); output under `eval/reports/series/NAME` or `eval/reports/stub/series/NAME`; run files `run-NN.json` and `.md`; after each run the summary is rewritten; Makefile target `eval-series` that fails without `RUNS` and `SERIES`
  - tests: `uv run pytest -q` passes; `make eval-series MODE=rag RUNS=2 SERIES=t009 EVAL_SET=eval/sets/v2.jsonl LIMIT=10` exits 0 and `eval/reports/stub/series/t009/series.json` has `n_runs` 2
- [ ] T010 [US2] Add the stub series step to the smoke-eval job in .github/workflows/ci.yml (NFR-003) {haiku/low}
  - objective: CI proves the series command and the summary schema on the stub, with no Azure call
  - plan: after the existing eval step: `uv run hrbot eval --mode rag --set eval/sets/v2.jsonl --runs 2 --series ci --limit 10`, then a `jq -e '.n_runs == 2'` on the summary; no new action
  - tests: `bash scripts/check_workflows.sh` exits 0; the two commands of the step exit 0 locally

## Phase 5: US3 Verdict

- [ ] T011 [US3] Write tests for the comparison in tests/unit/test_eval_compare.py (FR-006, FR-007, FR-008, SC-006) {sonnet/high}
  - objective: fix the verdict rule of research.md R-05 and every refusal of FR-006
  - plan: fixture series written by the test; tests for: verdict `better`, `worse` and `no difference shown` on constructed differences; `too few cases` under 8 cases; the interval of a constant difference is that constant; the same seed gives byte-identical `--json` output and another seed a different interval; refusals for eval set, corpus hash, provider, judge prompt version, case ids, equal modes in the default mode and different modes in `--not-worse`; unreadable and invalid files exit 1; `--not-worse 0.03` accepts and rejects (exit 0 and 1); `random.choices` is not used (source text check)
  - tests: `uv run pytest tests/unit/test_eval_compare.py -q` fails because scripts/eval_compare.py does not exist
- [ ] T012 [US3] Implement scripts/eval_compare.py (FR-006, FR-007, FR-008, NFR-001) {opus/high}
  - objective: two series in, one verdict per subset out, the same output for the same input
  - plan: standard library only, no import from hrbot; load and validate two series.json files; per subset the paired per-case differences, 10,000 resamples with `random.Random(seed)` and `int(rng.random() * n)`, nearest-rank 2.5 and 97.5 percentiles; table on stdout; `--json OUT`, `--seed`, `--not-worse MARGIN`; exit 1 on any refusal or a rejected candidate
  - tests: `uv run pytest -q` passes; `uv run ruff check --no-cache . && uv run mypy` exit 0
- [ ] T013 [US3] Prove the comparison end to end on two stub series and record it in docs/doctest.yaml (SC-003, NFR-003) {sonnet/medium}
  - objective: a reader can run series and comparison offline in two commands
  - plan: doctest entries `eval-series-stub` (rag and agentic, 2 runs, limit 10, v2 set) and `eval-compare-stub`; run the comparison twice with `--json` to two files and `cmp` them
  - tests: `make doccheck` exits 0; `cmp` of the two JSON outputs exits 0

## Phase 6: US4 Results a reader can check

- [ ] T014 [US4] Measure coverage on the Azure index and run the rag and agentic series (SC-001, SC-004) {sonnet/medium}
  - objective: the committed evidence: 5 runs per mode on the v2 set (D-031)
  - plan: owner: the Azure CLI default is the lab subscription (R-08) and the owner has been told the cost bound of R-07; `make ingest PROVIDER=azure`; `hrbot eval --coverage-only` on the Azure index, and if the headline share is above 0.50 go back to T007's rewrite step before any series; then `make eval-series PROVIDER=azure MODE=rag RUNS=5 SERIES=rag EVAL_SET=eval/sets/v2.jsonl` and the same for agentic on the same commit; no endpoint, tenant or subscription value in any file
  - tests: `uv run python scripts/check_eval.py --subset headline --max-full-coverage 0.50 eval/reports/series/rag/run-01.json` exits 0; `jq -e '.n_runs == 5' eval/reports/series/rag/series.json eval/reports/series/agentic/series.json` exits 0
- [ ] T015 [US4] Compare the two Azure series and commit the comparison (SC-003, SC-004) {sonnet/medium}
  - objective: the verdict per subset, computed once by the rule written before the runs (D-032)
  - plan: `uv run python scripts/eval_compare.py eval/reports/series/rag/series.json eval/reports/series/agentic/series.json --json eval/reports/series/compare-modes.json`; run it a second time to a scratch file and `cmp`; no rerun of a series to change a verdict
  - tests: the command exits 0 and prints a verdict for single, multi, chained, wide, headline and personal; `cmp` exits 0
- [ ] T016 [US4] Write tests for the new results generator in tests/unit/test_gen_results.py (FR-009, SC-005) {sonnet/medium}
  - objective: the chapter is a pure function of the two summaries and the comparison
  - plan: replace the report-pair fixtures with series and comparison fixtures; tests for: verdict word per subset in the text; N, spread, coverage and the rule are stated; `personal` has its own row and is not called a retrieval result; a "no difference shown" fixture produces a sentence that says so; `--check` exits 1 on a changed verdict word; unreadable input exits 1
  - tests: `uv run pytest tests/unit/test_gen_results.py -q` fails on the new tests only
- [ ] T017 [US4] Rewrite scripts/gen_results.py for series input and regenerate docs/04-results.md (FR-009, SC-005) {sonnet/high}
  - objective: docs/04-results.md states the verdict the data gives and how it was reached
  - plan: inputs `--rag`, `--agentic` (series.json) and `--compare` (compare-modes.json) with the committed paths as defaults; standard library only; keep `--out` and `--check`; regenerate the chapter; Makefile and ci.yml call it unchanged
  - tests: `uv run pytest -q` passes; `uv run python scripts/gen_results.py --check` exits 0; with the verdict word changed in a copy, `--check --out <copy>` exits 1
- [ ] T018 [US4] Write docs/05-eval-rigor.md and replace the single-pair claim in docs/03-agentic.md, README.md and docs/doctest.yaml (FR-009, FR-010) {sonnet/high}
  - objective: a reader sees why one pair of reports was not enough, how the hard set and the rule work, and how to rerun it
  - plan: 05 chapter: problem with numbers from D-027, coverage, the three kinds with one example each, series, the rule with its limits (research.md R-05 "What the interval covers"), commands, expected output, cost; 03: the caveat section points to 04 and 05; README stage table and checks; doctest: remove `eval-compare-multi`, add `eval-compare-modes` and `eval-coverage-headline`
  - tests: `make doccheck` exits 0; `grep -c "eval-compare-multi" docs/doctest.yaml` prints 0
- [ ] T019 [US4] Record the decision that replaces how SC-004 of spec 001 is checked (FR-010) {sonnet/low}
  - objective: the plane says which check stands for the rag-versus-agentic claim from now on
  - plan: `stf_capture_decision` on spec 001 with `corrects: ["D-027"]`: the series comparison of spec 002 replaces the single-pair gate, with the verdict of T015 quoted; no edit to the frozen files of spec 001
  - tests: `stf_verify` is clean and the decision id is named in docs/05-eval-rigor.md

## Phase 7: US5 Judging a change

- [ ] T020 [US5] Evaluate planner prompt v2 with a "not worse" comparison and keep or drop it (FR-008, SC-007) {sonnet/medium}
  - objective: a recorded outcome for the wording fix that was dropped on 2026-12-22
  - plan: on a scratch branch add `planner_v2.md` (the change of commit 5bfaa3a: square brackets only for passage numbers, a balance in plain words) with its unit test; owner: Azure login as in T014; run `SERIES=agentic-planner-v2 RUNS=5`; `uv run python scripts/eval_compare.py --not-worse 0.03 eval/reports/series/agentic/series.json eval/reports/series/agentic-planner-v2/series.json --json eval/reports/series/compare-planner-v2.json`; accepted: keep v2 and note that the committed agentic series is of v1; rejected: drop the prompt change and keep the series and comparison as evidence; record the outcome with `stf_capture_decision` and in docs/05-eval-rigor.md
  - tests: the comparison command prints `accepted` or `rejected` with the interval; `uv run pytest -q` passes; `make doccheck` exits 0

## Phase 8: Polish

- [ ] T021 Run every gate and review the change set (NFR-001, NFR-003, NFR-004, NFR-005) {fable/high}
  - objective: the spec's criteria hold together and nothing of spec 001 broke
  - plan: `uv run pytest -q`, `uv run ruff check --no-cache .`, `uv run mypy`, `make doccheck`, `make gitleaks`, `bash scripts/check_workflows.sh`; check that eval/sets/v1.jsonl and eval/reports/latest-*.json are unchanged since 508f5bb (`git diff --stat 508f5bb -- eval/sets/v1.jsonl eval/reports/latest-rag.json eval/reports/latest-agentic.json` is empty); grep the series files for `openai.azure.com`, tenant and subscription patterns; read docs/04 and docs/05 against the comparison JSON; write findings to verification.md
  - tests: every command above exits 0 and the two greps print nothing
