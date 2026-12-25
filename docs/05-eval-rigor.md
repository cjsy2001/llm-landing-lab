# 05. Eval rigor

A **series** is one mode run several times on the same eval set, at one commit, with a summary of the
runs: the mean, the lowest, the highest and the spread of each metric, and the mean score of each case.
The **comparison** takes two series and gives one verdict for each kind of question, `better`, `worse`,
`no difference shown` or `too few cases`, from the differences between the two series case by case.

## Try it offline

These three commands need no Azure and no network. They run each mode twice on the first ten cases of the
v2 set with the stub provider, then compare the two summaries.

```
make eval-series MODE=rag RUNS=2 SERIES=doc-rag EVAL_SET=eval/sets/v2.jsonl LIMIT=10 FRESH=1
make eval-series MODE=agentic RUNS=2 SERIES=doc-agentic EVAL_SET=eval/sets/v2.jsonl LIMIT=10 FRESH=1
uv run python scripts/eval_compare.py eval/reports/stub/series/doc-rag/series.json eval/reports/stub/series/doc-agentic/series.json
```

`FRESH=1` starts a series again. Without it a series continues where it stopped, and it refuses to
continue after a new commit, because a series never spans two commits. The files are written to
`eval/reports/stub/series/<name>/`, which git ignores.

The stub does not understand language, so the two modes score the same here and every row says
`no difference shown`. The run shows that the commands work and that the same input gives the same
output. The measured comparison on Azure OpenAI is added to this chapter when those series have run.
