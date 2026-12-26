# 05. Eval rigor

A **series** is one mode run several times on the same eval set, at one commit, with a summary of the
runs: the mean, the lowest, the highest and the spread of each metric, and the mean score of each case.
The **comparison** takes two series and gives one verdict for each kind of question, `better`, `worse`,
`no difference shown` or `too few cases`, from the differences between the two series case by case.

This chapter is about the method. The results are in [04-results.md](04-results.md).

Some words used below:

- A **mode** is a way to answer. `rag` searches once and answers. `agentic` is the
  [agent loop](03-agentic.md#the-loop), which can search several times.
- An **eval set** is a file of test questions. Each question is a **case**. A case names its expected
  answer and the documents that the answer needs.
- **Correctness** is the score of an answer against the expected answer, from 0 to 1. A model gives the
  score. This model is called the **judge**.
- A **passage** is a short piece of a document. One search returns the five best passages at most.

## Why one pair of reports was not enough

The first check ran each mode once and compared the two reports. It passed when `agentic` had the higher
mean correctness on the **multi-hop** cases: the cases whose answer needs more than one document. There
are 15 such `test` cases in eval set `v1`.

| Run, same commit and same corpus | rag | agentic |
|---|---|---|
| committed pair of reports | 0.917 | 0.940 |
| immediate repeat, not committed | 0.937 | 0.903 |

The repeat reversed the order. The gap between the modes (0.02 to 0.03) was no larger than the change of
one mode between two runs. This was recorded as decision D-027.

There were two causes:

1. **The set was too easy.** The **retrieval hit rate** is the share of cases where at least one expected
   document is among the passages. It was 1.000 on the multi-hop cases, in both modes. It does not show
   whether every needed document was found.
2. **One run is one sample.** The temperature of the model cannot be set, and the judge is a model too.
   So the scores move from run to run.

## Full-source coverage

A case has **full coverage** when one search, with the question as the query, returns every document that
the answer needs. **Full-source coverage** is the share of such cases. It needs no chat model and no judge.

A low share means that one search is often not enough. That is where an agent loop can help. So the new
hard cases had to meet a limit: at most 0.50 for `chained` and at most 0.50 for `wide`, on the Azure
index.

| Kind of case | Full-source coverage of one search |
|---|---|
| `chained` | 0.500 (6 of 12) |
| `wide` | 0.300 (3 of 10) |

The shares of the other kinds are in [04-results.md](04-results.md#full-source-coverage-of-rag).

## The three hard kinds

Eval set [`v2`](../eval/sets/v2.jsonl) has the cases of `v1` and 32 new hard cases. A series runs its 72
`test` cases: the 40 `test` cases of `v1` and the 32 hard ones. The hard cases are of three kinds.

**`chained` (12 cases).** The second fact can only be searched for once the first one is known. Example,
case `HC-002`:

> My employment started on 1 February 2027. What is the earliest date I can ask to fit my forty hours
> into four longer days?

It needs `workplace/working-hours.md`, which says that such a week can be requested only after probation,
and `onboarding/probation.md`, which says how long probation lasts. The question does not mention
probation. On the Azure index, one search did not return both documents.

**`wide` (10 cases).** The answer needs three or more documents. Example, case `HC-013`:

> How much will the company pay at most in one calendar year for my courses, for my fitness and to match
> my donations, all added up?

It needs `benefits/learning.md`, `benefits/wellness.md` and `benefits/volunteering.pdf`. On the Azure
index, one search did not return all three.

**`personal` (10 cases).** One policy fact together with the caller's own leave balance. Example, case
`HC-023`:

> I have been with the company for less than ten years. If my vacation balance on 31 December is the same
> as it is now, how many days will I lose?

It needs `leave/carryover.md` and the caller's vacation balance. The balance is not a document. Only mode
`agentic` has a tool that reads it. So a difference on these cases is not a result about search, and they
are reported in their own row.

`chained` and `wide` together are called `headline`. This is the main comparison of the two ways to
search.

## What a series is

All runs of a series have the same identity: mode, provider, models, prompt versions, parameters, corpus
hash, eval set, eval set hash, commit and case ids. A **hash** is a fingerprint of the content: it changes
when the content changes. So a series never spans two commits. A run that does not match is an error.

A series is a folder. It holds `run-01.json`, `run-02.json` and so on, each with a `.md` file, and the
summary `series.json` and `series.md`. The score of a case in a series is its mean over the runs.

An interrupted series continues where it stopped when you give the same command again. The runs that are
already there are kept.

## The rule and its limits

For each subset of cases, the comparison does this:

1. For each case, take the mean correctness of `agentic` minus that of `rag`.
2. Draw the cases again at random, with replacement, 10,000 times, with the fixed seed 20261223. Each
   time, take the mean of the differences.
3. Take the middle 95% of these means. This is the 95% interval.

The verdict is `better` when the whole interval is above zero, `worse` when it is below zero, and
`no difference shown` when it contains zero. A subset with fewer than 8 cases gets `too few cases` and no
interval. The rule was written before the series were run. The same two files always give the same
output.

The script has a second use, `--not-worse MARGIN`, to judge a change to one mode. It compares a series
before the change with a series after it. The change is accepted when the lower end of the interval over
all cases is above minus the margin. The margin of the lab is 0.03.

What the rule does not tell you:

- `no difference shown` does not mean that the modes score the same. It means that these cases cannot
  tell them apart.
- The interval covers which questions happen to be in the set. Averaging over 5 runs reduces the noise in
  the score of each case. The spread between runs is reported beside the interval and is not part of it.
- Each interval is at 95% on its own, with no correction for reading six of them. `headline` is made of
  the `chained` and `wide` cases, so it is not a separate piece of evidence.
- A subset has 10 to 25 cases. That the method fits sets this small is an assumption, not a test result.
- The hard cases were written to be hard for one search. They say nothing about how often real questions
  are like them.
- The corpus is small and synthetic. The judge is the same deployment as the one that answers, and no
  person scored answers.

The reasons for the rule are in [`research.md`](../specs/002-eval-rigor/research.md), section R-05.

## The decision

Decision D-037, recorded in the [decision log](../.stf/export/decisions.json) on 2026-12-25, replaces how
success criterion SC-004 of spec 001 is checked. SC-004 says that `agentic` scores higher correctness than
`rag` on the multi-hop cases. Its check was one pair of reports and `check_eval.py --compare`. From now on
the claim rests on the comparison of two series of 5 Azure runs on eval set `v2`. D-037 corrects D-027,
which stays as the record of the single-pair result.

## A change judged: planner prompt v2

The agent loop has one system prompt, the planner prompt. Version 2 changes its wording: square brackets
hold passage numbers only, and a leave balance is stated in plain words. With version 1 the model
sometimes wrote the name of a tool in square brackets after a balance.

The change was judged with `--not-worse`. Series A is the committed `agentic` series, made with planner
v1. Series B is a new series of 5 Azure runs with planner v2, on the commit that adds the prompt.

```
uv run python scripts/eval_compare.py --not-worse 0.03 eval/reports/series/agentic/series.json eval/reports/series/agentic-planner-v2/series.json
```

It prints:

```
subset      n  mean A  mean B    diff     low    high  verdict
all        72   0.828   0.831  +0.003  -0.021  +0.026  no difference shown
single     25   0.901   0.919  +0.019  -0.012  +0.057  no difference shown
multi      15   0.908   0.917  +0.009  -0.024  +0.044  no difference shown
chained    12   0.756   0.765  +0.009  -0.019  +0.044  no difference shown
wide       10   0.886   0.879  -0.006  -0.038  +0.040  no difference shown
headline   22   0.815   0.817  +0.002  -0.021  +0.031  no difference shown
personal   10   0.554   0.509  -0.045  -0.164  +0.064  no difference shown

margin 0.03, decided on the row of all cases

accepted
```

The outcome is `accepted`: on the row of all cases the lower end of the interval, -0.021, is above -0.03.
So planner v2 is kept (decision D-038). Read the outcome with these points in mind:

- `accepted` does not mean that v2 answers better. It means that these cases do not support a loss of
  more than 0.03.
- The outcome is decided on the row of all cases only. The `personal` row has 10 cases and a wide
  interval, -0.164 to +0.064.
- The committed `rag` and `agentic` series, and so the verdicts of [04-results.md](04-results.md), are of
  planner v1. That chapter shows it as `planner=v1`.
- The two series are on different commits, which `--not-worse` allows. The commit of series B is the one
  that adds the prompt.
- Series B stopped once in its second run when Azure could not be reached. It was continued the next day
  on the same commit, so run 1 is a day older than runs 2 to 5.

The files are [`series/agentic-planner-v2/series.md`](../eval/reports/series/agentic-planner-v2/series.md)
and [`series/compare-planner-v2.json`](../eval/reports/series/compare-planner-v2.json).

## Try it offline

These three commands need no Azure and no network. They run each mode twice on the first ten cases of the
v2 set with the stub provider, then compare the two summaries. The **stub** is a stand-in for the model
that runs on your machine.

```
make eval-series MODE=rag RUNS=2 SERIES=doc-rag EVAL_SET=eval/sets/v2.jsonl LIMIT=10 FRESH=1
make eval-series MODE=agentic RUNS=2 SERIES=doc-agentic EVAL_SET=eval/sets/v2.jsonl LIMIT=10 FRESH=1
uv run python scripts/eval_compare.py eval/reports/stub/series/doc-rag/series.json eval/reports/stub/series/doc-agentic/series.json
```

`FRESH=1` starts a series again. Without it a series continues where it stopped, and it refuses to
continue after a new commit. The files are written to `eval/reports/stub/series/<name>/`, which git
ignores.

The stub does not understand language, so the two modes score the same here. The first ten cases are all
of kind `single`, so the table has one row, and it says `no difference shown`. The run shows that the
commands work. It does not measure quality.

## Check the committed series offline

The Azure series and their comparison are committed. These three commands read those files only. The
first one computes the verdicts again. The other two check that the coverage of the first `rag` run is at
most 0.50 for `chained` and for `wide`.

```
uv run python scripts/eval_compare.py eval/reports/series/rag/series.json eval/reports/series/agentic/series.json
uv run python scripts/check_eval.py --subset chained --max-full-coverage 0.50 eval/reports/series/rag/run-01.json
uv run python scripts/check_eval.py --subset wide --max-full-coverage 0.50 eval/reports/series/rag/run-01.json
```

The committed files are:

- [`series/rag/series.md`](../eval/reports/series/rag/series.md): the rag series
- [`series/agentic/series.md`](../eval/reports/series/agentic/series.md): the agentic series
- [`series/compare-modes.json`](../eval/reports/series/compare-modes.json): the comparison

## Measure again on Azure

These commands call Azure OpenAI and cost money. See [Cost](#cost) first. You need an identity that holds
the role "Cognitive Services OpenAI User" on the account.

**Sign in.** The provider uses the sign-in of the Azure CLI. Set the CLI to the subscription of the lab,
and check the name that it prints. Give the endpoint in the shell only. Do not write the endpoint or the
subscription into a file of the repository.

```
az login
az account set --subscription "<subscription name>"
az account show --query name -o tsv
export AZURE_OPENAI_ENDPOINT=https://<account name>.openai.azure.com/openai/v1/
```

**Use `PROVIDER=azure` without `ENV=azure`.** Do not set `ENV=azure` in the shell or in `.env`. With it,
the balance tool picks a mock employee from a hash of the caller's id. The expected answers of the
`personal` cases are for the demo employee only.

**Build the index and check coverage.** These steps call the embedding model only.

```
make ingest PROVIDER=azure
PROVIDER=azure uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset chained
PROVIDER=azure uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset wide
```

**Run both series on one commit, then compare them.** Start from a clean working tree: the series records
the commit id, and it does not notice changes that are not committed. The committed series were made with
these commands:

```
make eval-series PROVIDER=azure MODE=rag RUNS=5 SERIES=rag EVAL_SET=eval/sets/v2.jsonl
make eval-series PROVIDER=azure MODE=agentic RUNS=5 SERIES=agentic EVAL_SET=eval/sets/v2.jsonl
uv run python scripts/eval_compare.py eval/reports/series/rag/series.json eval/reports/series/agentic/series.json --json eval/reports/series/compare-modes.json
```

**An Azure series is never overwritten.** The folders `rag` and `agentic` already hold the committed runs.
On a later commit the two series commands stop with an error, and `FRESH=1` is refused for Azure. To
measure again, give new names, for example `SERIES=rag-2` and `SERIES=agentic-2`, compare those two
folders, and write the result to a new file.

Your numbers will differ from the committed ones, because the answers and the judge's scores change from
run to run. The `chained` coverage was exactly at the limit of 0.50, so one more covered case would fail
that check.

## Expected output

The offline comparison of the two stub series ends with:

```
subset      n  mean A  mean B    diff     low    high  verdict
single     10   0.652   0.652  +0.000  +0.000  +0.000  no difference shown
```

The comparison of the committed series prints this. A is `rag` and B is `agentic`.

```
subset      n  mean A  mean B    diff     low    high  verdict
single     25   0.918   0.901  -0.017  -0.070  +0.028  no difference shown
multi      15   0.924   0.908  -0.017  -0.068  +0.033  no difference shown
chained    12   0.537   0.756  +0.219  +0.066  +0.396  better
wide       10   0.550   0.886  +0.335  +0.155  +0.523  better
headline   22   0.543   0.815  +0.272  +0.151  +0.398  better
personal   10   0.208   0.554  +0.346  +0.159  +0.522  better
```

The two coverage checks print:

```
check_eval: schema ok (eval/reports/series/rag/run-01.json)
check_eval: full_source_coverage[chained] 0.5 <= 0.5
```

```
check_eval: schema ok (eval/reports/series/rag/run-01.json)
check_eval: full_source_coverage[wide] 0.3 <= 0.5
```

A series command ends with one summary line. For the committed `rag` series the values are:

```
eval: series=rag mode=rag n_runs=5 cases=72 correctness_mean=0.7059 correctness_stdev=0.0083 summary=eval/reports/series/rag/series.json
```

## Cost

The cost below is an **estimate**, made before the runs. The reports do not record tokens, so the real
cost cannot be read from them.

- One `rag` run of 72 cases: about $0.20 (2 chat calls per case, one to answer and one to judge).
- One `agentic` run: about $0.31 (about 4 chat calls per case).
- Three series of 5 runs (`rag`, `agentic`, and one more `agentic` series to judge a prompt change):
  about 3,600 chat calls and **about $4**, with an upper bound of **$10**.

The estimate counts chat calls and leaves out the embedding calls. The prices behind it are those of
`gpt-5.4-mini` in `eastus2`, read on 2026-12-07 ([`research.md`](../specs/002-eval-rigor/research.md),
section R-07).

Time: the committed `rag` series took about 23 minutes and the `agentic` series about 39 minutes.
