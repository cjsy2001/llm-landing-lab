# 03. Agentic RAG

Stage 3 of the lab. The assistant of [stage 2](02-hardening.md) gets a second way to answer: a loop in which
the model decides what to search for, searches more than once, and can read the caller's own leave balance.
The big picture is in [00-architecture.md](00-architecture.md).

All numbers in this chapter were measured on 2026-12-22, on the owner's machine, against the Azure OpenAI
deployments of stage 2 (`gpt-5.4-mini` for chat and for the judge, `text-embedding-3-small` for embeddings).

## Problem

Single-pass RAG embeds the question once and gives the model the five best passages. Two kinds of question
do not fit that shape:

- **A question that needs two documents.** "Can an employee who is still in probation take paid parental
  leave, and how long is the probation period?" needs the parental leave policy and the probation policy.
  One embedding of the whole question has to land near both.
- **A question about the caller.** "How many vacation days do I have left?" is not in any policy document.
  The answer is a record in an HR system.

## What changes

| Area | Stage 2 (`mode: rag`) | Stage 3 (`mode: agentic`) |
|---|---|---|
| Retrieval | one search with the question | the model writes each search query; one search per fact |
| Tools | none | `search_hr_docs(query)` and `get_leave_balance(leave_type)` |
| Model calls per question | 1 | 2 or more, capped by `AGENT_MAX_STEPS` (default 6) |
| Caller's data | not available | the caller's own leave balance, from mock data |
| Trace | one retrieval, one model call | every model call, search and tool call, in order |

`mode: rag` is unchanged and stays the default. `POST /v1/ask` with `"mode": "agentic"` returned `422` in
stages 1 and 2 and now runs the loop.

## The loop

```mermaid
flowchart TD
  q["Question"] --> guard["Input guardrails<br/>(the same as mode rag)"]
  guard --> llm["Model call<br/>with the two tools offered"]
  llm -->|tool calls| tools["Run each tool call"]
  tools --> check["Check each result<br/>injection rules, relevance threshold, redaction"]
  check --> cap{"AGENT_MAX_STEPS<br/>tool turns used?"}
  cap -->|no| llm
  cap -->|yes| final["One model call<br/>with no tools offered"]
  llm -->|answer| cite["Keep the answer only if it is grounded"]
  final --> cite
```

1. The question passes the input guardrails of stage 2: injection rules, then the HR-topic gate.
2. The model gets one system prompt (`src/hrbot/agent/prompts/planner_v2.md`), the conversation so far, the
   question and the two tool definitions. It answers with tool calls or with text.
3. Each tool call runs, and its result goes back to the model as a tool message. Passages are numbered
   across the whole request, so `[6]` means the same passage in every later step. A passage that an earlier
   search already returned is not sent again.
4. Steps 2 and 3 repeat. After `AGENT_MAX_STEPS` turns with tool calls, the loop makes one more call that
   offers no tools, so the model has to answer with what it has.
5. The answer is kept only if it is grounded: it cites a passage number that exists, or a leave-balance
   result is behind it. Otherwise the answer is "I don't know."

## The two tools

| Tool | Argument | What it returns |
|---|---|---|
| `search_hr_docs` | `query` | the passages above the relevance threshold, in a `<documents>` block |
| `get_leave_balance` | `leave_type`: `vacation`, `sick` or `parental` | one sentence with the caller's remaining days |

`get_leave_balance` reads `data/mock_hr/employees.json`. It is mock data: there is no HR system behind it.

**The model cannot choose whose balance it reads.** The tool has one argument, the leave type. The employee
comes from the caller's identity, on the server:

- locally, every caller is the demo employee (`DEMO_EMPLOYEE_ID`);
- with `ENV=azure`, the object id in the caller's Entra ID token is hashed onto one of the mock employees.

An argument the tool does not declare, such as an `employee_id` the model invents, is dropped before the tool
runs. A question like "what is the balance of employee E-1002?" therefore cannot return another person's
record: the tool has no way to be asked for it.

## Guardrails in the loop

The checks of [stage 2](02-hardening.md#guardrails) run at more points, because the loop has more inputs.

| Where | Check |
|---|---|
| The question | injection rules and the HR-topic gate, as in `mode: rag` |
| A search query the model wrote | injection rules; an empty or matching query is rejected and nothing is embedded |
| Every passage a search returns | injection rules and the relevance threshold; a dropped passage never reaches the model |
| Every other tool result | injection rules; a matching result is replaced by a fixed "withheld" text |
| Every model call | the content filter of the Azure deployment |
| Tool results in the trace and the log | PII redaction |

## Traces

A request with `"debug": true` returns its trace. These three were recorded against Azure on 2026-12-22.
Chunk ids are shortened here. The wording of an answer differs from run to run.

**A two-document question.** "Can an employee who is still in probation take paid parental leave, and how
long is the probation period?"

In `mode: rag`, 3935 ms:

```
retrieve  sub_query="Can an employee who is still in probation take paid parental leave, and how long is the probation period?"  5 passages
llm       gpt-5.4-mini-2026-03-17  prompt=688 completion=47
```

In `mode: agentic`, 3021 ms:

```
llm       gpt-5.4-mini-2026-03-17  prompt=751 completion=56
retrieve  sub_query="paid parental leave probation eligibility"  5 passages
retrieve  sub_query="probation period length"                    5 passages
llm       gpt-5.4-mini-2026-03-17  prompt=1241 completion=52
```

The model split the question into two searches and asked for both in its first turn. Both modes gave the same
answer and cited the same three chunks (`leave/parental.md` once, `onboarding/probation.md` twice). On this
question the single search was already enough.

**A question about the caller.** "How many vacation days do I have left, and how many unused days can I carry
over into next year?", 2733 ms:

```
llm       gpt-5.4-mini-2026-03-17  prompt=752 completion=58
tool      get_leave_balance {"leave_type": "vacation"}  ->  "Your remaining vacation leave balance is 12.5 days."
retrieve  sub_query="vacation carry over unused days next year"  5 passages
llm       gpt-5.4-mini-2026-03-17  prompt=1189 completion=59
```

```
You have 12.5 vacation days left. [balance tool result] Up to 5 unused vacation days can be carried over into
next year; employees with 10 or more completed years of service on 31 December can carry over up to 8 days. [2]
```

The answer cites `leave/carryover.md`. `mode: rag` cannot answer the first half at all. One flaw is visible:
the model wrote the words "[balance tool result]" into the answer. The prompt says a balance needs no
citation number, and the model put a label there anyway. The prompt was not changed after the eval, so the
reports and the prompt version match.

**A one-document question.** "How many weeks of parental leave do I get?", 2559 ms: one model call, one
search (`"parental leave weeks"`), one model call. The loop costs a second model call even when one search is
enough.

**The step cap.** With `AGENT_MAX_STEPS=1` the two-document question ran as model call, search, model call,
and the last call offered no tools. Azure OpenAI accepted that request and the answer was the same.

## Eval

`make eval MODE=agentic PROVIDER=azure` and `make eval MODE=rag PROVIDER=azure`, run one after the other on the
same commit and the same corpus hash, on the 40 `test` cases of `eval/sets/v1.jsonl`:

| Mode | Subset | Cases | Retrieval hit rate | Groundedness | Correctness | p95 latency ms |
|---|---|---|---|---|---|---|
| rag | all | 40 | 1.000 | 0.999 | 0.914 | 6703 |
| agentic | all | 40 | 1.000 | 1.000 | 0.921 | 5501 |
| rag | single | 25 | 1.000 | 1.000 | 0.912 | 6703 |
| agentic | single | 25 | 1.000 | 1.000 | 0.909 | 4523 |
| rag | multi | 15 | 1.000 | 0.997 | 0.917 | 8201 |
| agentic | multi | 15 | 1.000 | 1.000 | 0.940 | 10497 |

The full reports are [`eval/reports/latest-agentic.md`](../eval/reports/latest-agentic.md) and
[`eval/reports/latest-rag.md`](../eval/reports/latest-rag.md).

These numbers are **one run of each mode**, on eval set `v1`. They are kept here as history. They are not
the evidence for a claim about the two modes. The multi-hop rows rest on **15 test cases**: 14 that need two
documents and 1 that needs three.

- **In the committed reports agentic scores higher on multi-hop correctness: 0.940 against 0.917.**
- **A second run reversed the order.** Both evals were run again right away, on the same commit and corpus.
  That time rag scored 0.937 on the multi-hop cases and agentic 0.903. The second pair of reports is not
  committed. On the `v1` set, one run of each mode could not tell the two modes apart: the gap between them
  (0.02 to 0.03) was no larger than the change of one mode between two runs.
- **In the committed reports the difference comes from 2 of the 15 cases.** EC-034 went from 0.55 to 0.80
  and EC-040 from 0.90 to 1.00. The other 13 cases have the same score in both modes.
- **The hit rate is high in both modes.** It counts a case when at least one expected document is found, so
  it does not show that all were. This corpus has 33 short documents, and the questions of `v1` leave the
  loop little to gain.
- **Why the scores move.** The model's temperature cannot be set, so the answers and the judge's scores
  differ between runs. With 15 cases, one case that moves by 0.3 moves the subset's score by 0.02.
- **Agentic is slower in the typical case.** The median latency of a multi-hop case is 3131 ms against
  1532 ms, and of a single-hop case 2914 ms against 1567 ms. The p95 values in the table are set by one or
  two slow calls per run and do not show this.
- **Eval set `v1` has no question about the caller's own balance.** For these numbers, the leave-balance tool
  is covered by unit tests and by the trace above only.
- The notes of [stage 2](02-hardening.md#eval) still hold: latency is measured in process, the temperature
  is the model's default, and the judge is the same model as the one that answers.

### Where the claim is now

A later spec replaced the check on one pair of reports (decision D-037). It compares two series of 5 Azure
runs of each mode on eval set `v2`, which adds harder cases and cases about the caller's balance to the
cases of `v1`. The verdicts are in [04-results.md](04-results.md): on the 15 multi-hop cases of `v1` there
is no difference shown, and on the harder `chained` and `wide` cases agentic is better. How the series and
the rule work, and what they do not show, is in [05-eval-rigor.md](05-eval-rigor.md).

### Gates

The gates on the two committed reports of this chapter are commands:

```
uv run python scripts/check_eval.py --max-p95-ms 25000 eval/reports/latest-agentic.json
uv run python scripts/check_eval.py --subset single --min-hit 0.80 --max-refused 0 --max-p95-ms 8000 eval/reports/latest-rag.json
```

They check latency, hit rate and refusals. They do not compare the two modes.

## Commands

Locally, with the stub provider. The stub has a scripted planner: it searches once, and it calls the
balance tool when the question contains the word "balance".

```
make eval MODE=agentic LIMIT=10
```

```
make run
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"What is my vacation leave balance?","mode":"agentic","debug":true}'
```

With Azure, after `az login` as a principal that holds "Cognitive Services OpenAI User" on the account:

```
export AZURE_OPENAI_ENDPOINT=https://<account name>.openai.azure.com/openai/v1/
make ingest PROVIDER=azure
make eval MODE=agentic PROVIDER=azure
make eval MODE=rag PROVIDER=azure
```

## Expected output

`make eval MODE=agentic LIMIT=10` ends with a summary line. As in stage 2, the stub's correctness is low by
design:

```
eval: mode=agentic cases=10 retrieval_hit_rate=1.0000 groundedness=0.9595 correctness=0.6522 p95_latency_ms=3 report=eval/reports/stub/…-agentic.json
```

The local request returns a trace with four steps: a model call, a search, the `get_leave_balance` tool call
and a model call. The stub extracts sentences from the passages, so its answer text does not state the
balance; the tool result is in the trace.

The p95 gate on the committed agentic report:

```
check_eval: schema ok (eval/reports/latest-agentic.json)
check_eval: p95_latency_ms[all] 5501 <= 25000.0
```
