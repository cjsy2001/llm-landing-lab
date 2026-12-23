# Tasks: Eval Rigor

> seq: 002 · eval-rigor · from plan.md and research.md · 2026-12-23
>
> plan.md and research.md are frozen: a fact found during a task goes to `specs/002-eval-rigor/verification.md`.
> A plan line that starts with `owner:` needs the repo owner (Azure login, pushes, merges). No task calls
> Azure OpenAI before T022, the first task of Phase 6. Merge points: one pull request after Phase 5, one
> after Phase 8. Revised on 2026-12-23 after the analysis (F-01 to F-15); T022 was added then and runs
> before T014.

## Phase 1: Setup

- [X] T001 Create specs/002-eval-rigor/verification.md and the series folder, and let git track the series in .gitignore (SC-004, NFR-005) {haiku/low}
  - objective: a place for facts found during the tasks, and a report layout (plan.md § Series identity and layout) whose Azure series can be committed
  - plan: write verification.md with an empty table (id, task, status, date, source, result); add the line `!eval/reports/series/` to .gitignore after the two `latest-*` exceptions (research.md R-06); add `eval/reports/series/.gitkeep`; write the three check-ignore results to verification.md
  - tests: `test -f specs/002-eval-rigor/verification.md && test -f eval/reports/series/.gitkeep` exits 0; `git check-ignore -q eval/reports/series/.gitkeep` exits 1 and `git check-ignore -q eval/reports/series/rag/series.json` exits 1 (not ignored); `git check-ignore -q eval/reports/stub/series/ci/series.json` exits 0 (still ignored)

## Phase 2: Foundational

- [X] T002 Write tests for case kinds, the new subsets and full-source coverage in tests/unit/test_eval.py (FR-001, FR-002, FR-011) {sonnet/medium}
  - objective: fix the behaviour of plan.md § Subsets and kinds and research.md R-02 before the code changes
  - plan: tests for: `kind` read from a case line and derived from `hops` when absent; an unknown kind is an error; `full_coverage` true only when every expected source is among the first retrieval's passages; subsets `chained`, `wide`, `personal`, `headline` in counts and metrics; `multi` holds only derived `multi` cases; `personal` is not in `headline`; a new report has `eval_set_sha256`, the SHA-256 of the eval set file's bytes; a v1 report without the new keys still passes `check_eval.py --schema-only`; `--max-full-coverage` passes and fails
  - tests: `uv run pytest tests/unit/test_eval.py -q` fails on the new tests only
- [X] T003 Implement kinds, subsets and full-source coverage in src/hrbot/eval/runner.py, metrics.py, report.py and scripts/check_eval.py (FR-001, FR-002, FR-005, FR-011) {sonnet/high}
  - objective: every new report carries `eval_set_sha256`, `kind` and `full_coverage` per case and the new subsets, and old reports stay valid (NFR-005)
  - plan: `EvalCase.kind`; `--subset` choices in cli.py; one retrieval of the question for coverage in both modes (reuse the rag retrieval function; no chat call); `summarize` with the new subsets and `full_source_coverage`; `eval_set_sha256` at the top level of the report; Markdown report rows; in check_eval.py the new keys are optional and `--max-full-coverage X` is checked on `--subset`
  - tests: `uv run pytest -q` passes; `uv run python scripts/check_eval.py --schema-only eval/reports/latest-rag.json` exits 0; `make eval MODE=rag LIMIT=10` exits 0

## Phase 3: US1 Hard set

- [ ] T004 [US1] Write tests for the v2 eval set rules in the existing tests of scripts/check_data.py (FR-003) {sonnet/medium}
  - objective: the data check rejects a broken hard case before any case is written
  - plan: find the test file that covers check_data.py (or create tests/unit/test_check_data.py); cases on temp files: a source not in the corpus, a `chained` case with one source, a `wide` case with two sources, a `personal` case with no source, a repeated id, a repeated question, an unknown kind, a wide or personal case whose `hops` is not its number of sources, a v1 line that differs from v1.jsonl, fewer than 8 test cases of a kind, fewer than 30 hard test cases
  - tests: `uv run pytest tests/unit -q -k check_data` fails on the new tests only
- [ ] T005 [US1] Implement the v2 checks in scripts/check_data.py (FR-003, SC-002) {sonnet/medium}
  - objective: `check_data.py` validates eval/sets/v2.jsonl when the file exists and keeps every v1 check
  - plan: `check_eval_v2`: the first 50 lines equal v1.jsonl byte for byte; hard cases have `kind` in chained, wide, personal; sources at least 2 (chained), 3 (wide), 1 (personal), all in the corpus and not under `_planted`; `hops` 2 or 3 for chained and equal to the number of sources for wide and personal (research.md R-03); ids `HC-NNN` unique; questions unique across the file; at least 30 hard `test` cases and 8 per kind
  - tests: `uv run pytest tests/unit -q -k check_data` passes; `uv run python scripts/check_data.py` exits 0
- [ ] T006 [US1] Add a coverage-only eval run to src/hrbot/cli.py and src/hrbot/eval/runner.py (FR-002) {sonnet/medium}
  - objective: coverage of a whole set can be measured without a chat or judge call, so cases can be written against it (research.md R-03)
  - plan: test first in tests/unit/test_eval.py; `hrbot eval --coverage-only --set F [--subset S]` embeds each question, retrieves once, prints `id kind full_coverage` per case and the share per subset, writes no report, exits 0
  - tests: `uv run pytest tests/unit/test_eval.py -q` passes; `uv run hrbot eval --coverage-only --mode rag --set eval/sets/v1.jsonl` prints a share for `multi`
- [ ] T007 [US1] Write the 32 hard cases in eval/sets/v2.jsonl (FR-001, SC-002) {opus/high}
  - objective: 12 chained, 10 wide and 10 personal cases whose answers are fully determined by the corpus and the mock employee data
  - plan: read every document under data/corpus (not `_planted`) and data/mock_hr/employees.json; write each case with question, expected_answer, expected_sources (all needed documents), hops, split `test`, kind; personal cases are for employee E-1001; check every expected answer against the quoted source lines and keep a table of case id, sources and the quoted facts in verification.md; measure with `--coverage-only` on the stub index and rewrite cases until the stub share is at most 0.50 for chained and for wide, each; record the two shares in verification.md; the stub share is an aid for writing, and SC-001 on the Azure index is T022's; if that needs new documents, stop and report (research.md R-03 fallback)
  - tests: `uv run python scripts/check_data.py` exits 0; `uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset chained` and the same with `--subset wide` each print a share of at most 0.50 on the stub index

## Phase 4: US2 Series of runs

- [ ] T008 [US2] Write tests for the series summary in tests/unit/test_series.py (FR-004, FR-005) {sonnet/medium}
  - objective: fix the summary of plan.md § Series identity and layout
  - plan: fixture run reports written by the test; tests for: mean, min, max and sample standard deviation per subset and metric; stdev 0 for one run; per-case means; identity fields copied; runs that differ in any identity field (mode, provider, models, prompt versions, corpus hash, eval set, eval set hash, git sha, params) or in case ids are refused, one test per field; a subset with no case is left out of `subsets`; the summary has only the listed keys; Markdown has one row per subset; resume keeps a matching run file and refuses a non-matching one, including one of another commit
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
  - plan: fixture series written by the test; tests for: verdict `better`, `worse` and `no difference shown` on constructed differences; `too few cases` for 1 to 7 cases and no row for a subset in neither summary; the default mode prints single, multi, chained, wide, headline, personal and no `all` row; the interval of a constant difference is that constant; the same seed gives byte-identical `--json` output and another seed a different interval; refusals for eval set, eval set hash, corpus hash, provider, models, judge prompt version, `n_runs`, case ids, equal modes in the default mode, different commits in the default mode and different modes in `--not-worse`; `--not-worse` accepts two series of different commits and planner prompt versions; unreadable and invalid files exit 1; `--not-worse 0.03` prints `all` first and decides on `all` only (D-035): accepted with exit 0 when a small subset alone is below the margin, rejected with exit 1 when `all` is below it, rejected when `all` has fewer than 8 cases; `random.choices` is not used (source text check)
  - tests: `uv run pytest tests/unit/test_eval_compare.py -q` fails because scripts/eval_compare.py does not exist
- [ ] T012 [US3] Implement scripts/eval_compare.py (FR-006, FR-007, FR-008, NFR-001) {opus/high}
  - objective: two series in, one verdict per subset out, the same output for the same input
  - plan: standard library only, no import from hrbot; load and validate two series.json files; per subset the paired per-case differences, 10,000 resamples with `random.Random(seed)` and `int(rng.random() * n)`, nearest-rank 2.5 and 97.5 percentiles; table on stdout with the rows of plan.md § Comparison output; `--json OUT`, `--seed`, `--not-worse MARGIN` decided on the `all` row only, last line `accepted` or `rejected`; exit 1 on any refusal or a rejected candidate
  - tests: `uv run pytest -q` passes; `uv run ruff check --no-cache . && uv run mypy` exit 0
- [ ] T013 [US3] Prove the comparison end to end on two stub series, in a new docs/05-eval-rigor.md and docs/doctest.yaml (SC-003, NFR-003) {sonnet/medium}
  - objective: a reader can run two series and the comparison offline in three commands
  - plan: create docs/05-eval-rigor.md with a title, two sentences on what a series and the comparison are, and the three commands in a code block (T018 writes the rest of the chapter); doctest entries with that chapter: `eval-series-stub-rag` and `eval-series-stub-agentic` (2 runs, limit 10, v2 set) and `eval-compare-stub` on the two stub summaries; each `run` is verbatim in the chapter (research.md R-06); link the chapter from README.md so the link check passes; run the comparison twice with `--json` to two scratch files and `cmp` them
  - tests: `make doccheck` exits 0; `cmp` of the two JSON outputs exits 0

## Phase 6: US4 Results a reader can check

- [ ] T022 [US4] Measure coverage on the Azure index and rewrite hard cases until SC-001 holds in eval/sets/v2.jsonl (FR-001, FR-002, SC-001) {opus/high}
  - objective: the hard set is hard on the index the series run on: coverage at most 0.50 for chained and for wide, each (D-036), before any series is run
  - plan: owner: `az account show --query name -o tsv` prints the lab subscription's name (research.md R-08; the name goes to no file) and the endpoint is in the shell environment; `make ingest PROVIDER=azure` (embedding calls only); `PROVIDER=azure uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset chained` and `--subset wide`; rewrite or replace chained and wide cases as in T007 (answers checked against quoted source lines, table in verification.md) until both shares are at most 0.50; `check_data.py` must pass after every rewrite; record the Azure and stub shares in verification.md, where the stub share is information only; commit eval/sets/v2.jsonl before T014 so the series have one commit and one `eval_set_sha256`; if the 33 documents are not enough, stop, tell the owner, and only with the owner's go add up to 6 documents and update what research.md R-03 lists
  - tests: `uv run python scripts/check_data.py` exits 0; the two `--coverage-only` commands on the Azure index each print a share of at most 0.50; `uv run pytest -q` passes
- [ ] T014 [US4] Run the rag and agentic series on Azure (SC-001, SC-004) {sonnet/medium}
  - objective: the committed evidence: 5 runs per mode on the v2 set (D-031)
  - plan: after T022, on a clean working tree; owner: `az account show --query name -o tsv` prints the lab subscription's name (R-08) and the owner has been told the cost bound of R-07; `make eval-series PROVIDER=azure MODE=rag RUNS=5 SERIES=rag EVAL_SET=eval/sets/v2.jsonl` and the same for agentic on the same commit; no change to eval/sets/v2.jsonl in this task: if a coverage check fails, stop and reopen T022; no endpoint, tenant or subscription value in any file
  - tests: `uv run python scripts/check_eval.py --subset chained --max-full-coverage 0.50 eval/reports/series/rag/run-01.json` exits 0 and the same with `--subset wide` exits 0; `jq -e '.n_runs == 5' eval/reports/series/rag/series.json` exits 0 and `jq -e '.n_runs == 5' eval/reports/series/agentic/series.json` exits 0; `git check-ignore -q eval/reports/series/rag/series.json` exits 1
- [ ] T015 [US4] Compare the two Azure series and commit the comparison (SC-003, SC-004) {sonnet/medium}
  - objective: the verdict per subset, computed once by the rule written before the runs (D-032)
  - plan: `uv run python scripts/eval_compare.py eval/reports/series/rag/series.json eval/reports/series/agentic/series.json --json eval/reports/series/compare-modes.json`; run it a second time to a scratch file and `cmp`; no rerun of a series to change a verdict
  - tests: the command exits 0 and prints a verdict for single, multi, chained, wide, headline and personal; `cmp` exits 0
- [ ] T016 [US4] Write tests for the new results generator in tests/unit/test_gen_results.py (FR-009, SC-005) {sonnet/medium}
  - objective: the chapter is a pure function of the two summaries and the comparison
  - plan: replace the report-pair fixtures with series and comparison fixtures; tests for: verdict word per subset in the text; N, spread, coverage per kind and the rule are stated; the prompt versions of each series are printed; `personal` has its own row and is not called a retrieval result; a "no difference shown" fixture produces a sentence that says so; `--check` exits 1 on a changed verdict word; unreadable input exits 1
  - tests: `uv run pytest tests/unit/test_gen_results.py -q` fails on the new tests only
- [ ] T017 [US4] Rewrite scripts/gen_results.py for series input and regenerate docs/04-results.md (FR-009, SC-005) {sonnet/high}
  - objective: docs/04-results.md states the verdict the data gives and how it was reached
  - plan: inputs `--rag`, `--agentic` (series.json) and `--compare` (compare-modes.json) with the committed paths as defaults; standard library only; keep `--out` and `--check`; regenerate the chapter; Makefile and ci.yml call it unchanged
  - tests: `uv run pytest -q` passes; `uv run python scripts/gen_results.py --check` exits 0; with the verdict word changed in a copy, `--check --out <copy>` exits 1
- [ ] T018 [US4] Complete docs/05-eval-rigor.md and replace the single-pair claim in docs/03-agentic.md, README.md and docs/doctest.yaml (FR-009, FR-010) {sonnet/high}
  - objective: a reader sees why one pair of reports was not enough, how the hard set and the rule work, and how to rerun it
  - plan: 05 chapter (started by T013, its three offline commands stay verbatim): problem with numbers from D-027, coverage, the three kinds with one example each, series, the rule with its limits (research.md R-05 "What the interval covers"), commands, expected output, cost; 03: the caveat section points to 04 and 05; README stage table and checks; doctest: remove `eval-compare-multi`, add `eval-compare-modes`, `eval-coverage-chained` and `eval-coverage-wide`, all with chapter docs/05-eval-rigor.md
  - tests: `make doccheck` exits 0; `grep -c "eval-compare-multi" docs/doctest.yaml` prints 0
- [ ] T019 [US4] Record the decision that replaces how SC-004 of spec 001 is checked (FR-010) {sonnet/low}
  - objective: the plane says which check stands for the rag-versus-agentic claim from now on
  - plan: `stf_capture_decision` on spec 001 with `corrects: ["D-027"]`: the series comparison of spec 002 replaces the single-pair gate, with the verdict of T015 quoted; no edit to the frozen files of spec 001
  - tests: `stf_verify` is clean and the decision id is named in docs/05-eval-rigor.md

## Phase 7: US5 Judging a change

- [ ] T020 [US5] Evaluate planner prompt v2 with a "not worse" comparison and keep or drop it (FR-008, SC-007) {sonnet/medium}
  - objective: a recorded outcome for the wording fix that was dropped on 2026-12-22
  - plan: on a scratch branch add `planner_v2.md` (the change of commit 5bfaa3a: square brackets only for passage numbers, a balance in plain words) with its unit test; owner: the `az account show` check and the cost bound as in T014; run `SERIES=agentic-planner-v2 RUNS=5`; `uv run python scripts/eval_compare.py --not-worse 0.03 eval/reports/series/agentic/series.json eval/reports/series/agentic-planner-v2/series.json --json eval/reports/series/compare-planner-v2.json`; the outcome is the last line, decided on the `all` row only (D-035); accepted: keep v2 and say in docs/05-eval-rigor.md that the committed agentic series and the verdict of docs/04-results.md are of planner v1, which docs/04 shows as `planner=v1`; rejected: drop the prompt change and keep the series and comparison as evidence; record the outcome with `stf_capture_decision` and in docs/05-eval-rigor.md
  - tests: the comparison command prints `accepted` or `rejected` with the interval; `uv run pytest -q` passes; `make doccheck` exits 0

## Phase 8: Polish

- [ ] T021 Run every gate and review the change set (NFR-001, NFR-003, NFR-004, NFR-005) {fable/high}
  - objective: the spec's criteria hold together and nothing of spec 001 broke
  - plan: `uv run pytest -q`, `uv run ruff check --no-cache .`, `uv run mypy`, `make doccheck`, `make gitleaks`, `bash scripts/check_workflows.sh`; check that eval/sets/v1.jsonl and eval/reports/latest-*.json are unchanged since 508f5bb (`git diff --stat 508f5bb -- eval/sets/v1.jsonl eval/reports/latest-rag.json eval/reports/latest-agentic.json` is empty); grep the series files for `openai.azure.com`, tenant and subscription patterns; read docs/04 and docs/05 against the comparison JSON; write findings to verification.md
  - tests: every command above exits 0 and the two greps print nothing
