# Research: Eval Rigor

> seq: 002 · eval-rigor · phase: plan · 2026-12-23 · inputs: spec.md, D-031, D-032, D-033, D-027 of spec 001
>
> Facts come from this repository's code and reports (read on 2026-12-23 at commit 508f5bb), from command
> output, or from a cited page. What is not verified is listed under Assumptions.

## R-01 Why the current comparison cannot decide <!-- Source: spec.md#Overview -->

**Facts.**
- `retrieval_hit` is true "when any hit comes from an expected source document"
  (`src/hrbot/eval/metrics.py`). A two-document case counts as a hit when one of its two documents is found.
- The committed rag report has `retrieval_hit_rate` 1.0 on `multi` (15 cases), and so has the agentic one
  (`eval/reports/latest-rag.json`, `latest-agentic.json`).
- Retrieval depth is `TOP_K = 5` chunks (`src/hrbot/rag/retrieve.py`); the corpus has 33 documents.
- Multi-hop correctness seen so far, same commit and corpus unless noted: agentic 0.940, 0.903, and 0.904
  (planner v2, 2026-12-22); rag 0.917 and 0.937 (D-027 of spec 001 and this session's run).
- The gate is `ours > theirs` on one pair of reports (`scripts/check_eval.py --compare`).

**Decision.** Measure whether every needed source was retrieved (R-02), write cases where it is not (R-03),
and decide from several runs (R-04, R-05).

## R-02 Full-source coverage <!-- Source: spec.md#FR-002, spec.md#SC-001 -->

**Decision.** A case has full coverage when every document in `expected_sources` appears among the
passages of the **first** retrieval of the question, at `TOP_K`. It is computed in both modes from one
retrieval call with the question as the query, so it describes the question, not the mode. It is stored per
case as `full_coverage` and averaged per subset as `full_source_coverage`.

**Rationale.** It is the direct test of "one retrieval pass is not enough", it needs no model call, and it
can be computed for a whole set in seconds, which lets the cases be written against it.

**Alternatives.** Use the existing any-source hit (cannot tell the cases apart: it is 1.0 everywhere).
Compute coverage from the passages the mode actually used (differs by mode and so cannot define the set).

## R-03 The hard cases <!-- Source: spec.md#FR-001, spec.md#FR-003, spec.md#SC-002 -->

**Decision.** A new file `eval/sets/v2.jsonl` holds the 50 lines of `v1.jsonl` unchanged, followed by 32
`test` cases with ids `HC-001`…: 12 `chained`, 10 `wide`, 10 `personal`. Each has a `kind` key. A v1 line has
no `kind`; its kind is derived as `single` (hops 1) or `multi` (hops above 1). `v1.jsonl` is not touched.

- `chained`: the question names the first fact only by description, and the second document is found by a
  term that appears in the first document and not in the question. `hops` 2 or 3.
- `wide`: the answer needs facts from at least 3 documents. `hops` equals the number of sources.
- `personal`: one policy fact plus the caller's balance. The eval's caller is the demo principal, employee
  `E-1001` (`demo_employee_id` in `src/hrbot/config.py`; vacation 12.5, sick 5, parental 0, carry-over cap 5
  in `data/mock_hr/employees.json`). The expected answer contains the figure, so `mode=rag` cannot be right.

**No `dev` hard cases.** Nothing is tuned on answers in this spec (D-032). The cases are tuned on coverage
only, which is the property that defines them.

**Risk and fallback.** With 33 documents and 5 passages, `wide` cases may still be fully covered. The
authoring task measures coverage on the stub index and on the Azure index and rewrites or replaces cases
until SC-001 holds. If it cannot be reached with the 33 documents, up to 6 synthetic documents are added
(A-001 of the spec); every series is then run after that change.

## R-04 Series of runs <!-- Source: spec.md#FR-004, spec.md#FR-005, spec.md#NFR-002, D-031 -->

**Facts.** `hrbot eval` runs the `test` cases once and writes `<run_id>-<mode>.json`, `.md` and
`latest-<mode>.*` (`src/hrbot/eval/runner.py`, `report.py`, `cli.py`). `run_id` has second resolution. A
40-case Azure agentic run took about 4 minutes on 2026-12-22.

**Decision.** `hrbot eval --runs N --series NAME` writes `eval/reports/series/NAME/run-01.json` … and
`series.json`, `series.md`. `--runs` has no default; without it the command behaves as today. A run file
that exists and matches the series identity is kept, so an interrupted series continues where it stopped.
A run file that does not match the identity is an error, never overwritten.

**Rationale.** Five Azure runs of about 72 cases take roughly 35 minutes for agentic; a provider error in
run 4 must not cost the first three.

## R-05 The verdict rule <!-- Source: spec.md#FR-007, spec.md#FR-008, spec.md#NFR-001, D-033 -->

**Decision.** For each subset, take each case's mean correctness over the N runs of each series, form the
per-case difference, and resample the cases with replacement 10,000 times with a fixed seed. The interval
is the 2.5th and 97.5th percentile (nearest rank) of the resampled mean differences. Verdict: `better` when
the lower end is above 0, `worse` when the upper end is below 0, else `no difference shown`. A subset with
fewer than 8 cases gets `too few cases` and no interval. "Not worse" mode accepts the candidate when the
lower end of (candidate minus baseline) is above `-margin`; the lab's margin is 0.03 (D-033).

**Source for the method.** Paired bootstrap resampling over test items to compare two systems is the method
of P. Koehn, "Statistical Significance Tests for Machine Translation Evaluation", EMNLP 2004, pages 388–395
(<https://aclanthology.org/W04-3250/>; title, author and venue read from the page on 2026-12-23, the abstract
was not on the page). That the method fits sets of 30 to 70 cases is Assumption A-002.

**Reproducibility.** Python's documentation says: "Most of the random module's algorithms and seeding
functions are subject to change across Python versions, but two aspects are guaranteed not to change", one
being "The generator's random() method will continue to produce the same sequence when the compatible seeder
is given the same seed" (<https://docs.python.org/3/library/random.html>, "Notes on Reproducibility", read
2026-12-23). So indices are drawn as `int(rng.random() * n)` from `random.Random(seed)`, and
`random.choices` is not used. The seed (default 20261223) and the number of resamples are written to the
output.

**What the interval covers.** Averaging over 5 runs reduces run-to-run noise in each case's score;
resampling cases covers which questions happen to be in the set. The spread between runs is reported
beside it (FR-005) and is not folded into the interval. The chapter says this.

**Alternatives.** A t-test on per-case differences (assumes a distribution the 0-to-1 scores do not have).
Comparing the means of the 5 run means (5 points per side, ignores the pairing by case). Fewer or more
resamples (10,000 runs in well under a second for 70 cases).

## R-06 Where the code goes <!-- Source: spec.md#NFR-001, spec.md#NFR-005 -->

**Facts.** `scripts/check_eval.py` and `scripts/gen_results.py` are standard library only and import nothing
from `hrbot`. `check_eval.py` validates a fixed list of top-level and case keys. `scripts/check_data.py`
checks `eval/sets/v1.jsonl` against the corpus. `.github/workflows/ci.yml` has a `smoke-eval` job (stub, 10
cases) and a `doccheck` job that runs `scripts/doccheck.py` and `scripts/gen_results.py --check`.
`docs/doctest.yaml` has the entry `eval-compare-multi` for the single-pair gate. The tags `stage-1` to
`stage-3` are tested by `.github/workflows/stages.yml` on their own checkouts.

**Decision.** The series summary is built in `src/hrbot/eval/series.py` (standard library only). The
comparison is a new standard-library script `scripts/eval_compare.py` that reads two `series.json` files.
New report keys (`kind`, `full_coverage` per case; `full_source_coverage` and the new subsets in `metrics`
and `counts`) are optional in `check_eval.py`, so every report of spec 001 still validates.

## R-07 Cost and run time of the Azure series <!-- Source: spec.md#NFR-002 -->

**Facts.** Prices: gpt-5.4-mini input $0.75 and output $4.50 per 1M tokens, eastus2 (A-010 in
`specs/001-llm-landing-lab/verification.md`, read 2026-12-07). Traces in `docs/03-agentic.md` show 750 to
1,200 prompt tokens and about 60 completion tokens per agentic model call.

**Estimate (Assumption A-007).** 72 cases per run. rag: 2 chat calls per case (answer, judge), about 2,700
input and 140 output tokens, so about $0.20 a run. agentic: about 4 chat calls per case, about 4,500 input
and 200 output tokens, so about $0.31 a run. Three series of 5 runs (rag, agentic, agentic with planner
v2): about 3,600 chat calls and **about $4**, with an upper bound of $10 stated to the owner before the
first run. Run time: about 25 minutes for the rag series and 35 minutes for each agentic series.

## R-08 Azure sign-in for the runs <!-- Source: spec.md#NFR-004 -->

**Facts.** The provider uses `DefaultAzureCredential()` for a local run
(`src/hrbot/providers/azure_openai.py`), and azure-identity's `DefaultAzureCredential` rejects a `tenant_id`
argument and gives its CLI credential none (installed source, `azure/identity/_credentials/default.py`). On
2026-12-22 the CLI's default subscription was in another tenant than the lab and the eval could only run
with tokens requested for the lab tenant.

**Decision.** No code change. Before an Azure series the owner sets the CLI default to the lab subscription
(`az account set`), and the task checks it with a command that prints no id. The endpoint is passed in the
shell environment only.

## Assumptions

- **A-002** (spec) The paired bootstrap is adequate for 30 to 70 cases. Not verified beyond the citation.
- **A-007** The cost estimate of R-07. Replaced by nothing: reports do not record tokens. The owner is told
  the bound before the first run.
- **A-008** `chained` cases with coverage at most 0.50 can be written against the present corpus. Verified
  by the authoring task; fallback in R-03.
