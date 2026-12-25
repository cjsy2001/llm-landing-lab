# 00. Architecture

This lab builds one HR assistant, `hrbot`, in three stages. Each stage is a git tag with a matching chapter.
The assistant answers questions about a synthetic HR corpus. It cites the passages it used, and it says
"I don't know." when the corpus does not hold the answer.

| Stage | What it adds | Chapter |
|---|---|---|
| 1 | Basic RAG: ingest, retrieve, grounded answer with citations, conversation memory, a request trace | [01-basic-rag.md](01-basic-rag.md) |
| 2 | Production hardening: guardrails, an eval harness, telemetry export, CI gates, Azure | [02-hardening.md](02-hardening.md) |
| 3 | Agentic RAG: a tool-calling loop with multi-hop retrieval | [03-agentic.md](03-agentic.md) |

All three stages are built. This chapter describes the core that stage 1 laid down and that the later stages
keep: the four verbs, the request path, the provider interface and the settings. What stages 2 and 3 put on
top is listed in [What stages 2 and 3 add](#what-stages-2-and-3-add) and explained in their chapters. The
comparison of the two modes is in [04-results.md](04-results.md), and how it is made is in
[05-eval-rigor.md](05-eval-rigor.md).

## Perceive, reason, remember, act

The code is organised around four verbs. Here is where each one lives.

| Verb | What it does | Package |
|---|---|---|
| Perceive | Reads the corpus, splits it into chunks, turns the chunks into vectors | `src/hrbot/ingest/` |
| Reason | Finds the relevant passages and writes a cited answer | `src/hrbot/rag/` |
| Remember | Keeps the vectors and the recent turns of each conversation | `src/hrbot/index/`, `src/hrbot/memory/` |
| Act | Returns the answer, its citations and, on request, the trace over HTTP | `src/hrbot/api/`, `src/hrbot/telemetry/` |

## The stage 1 request path

```mermaid
flowchart LR
  user(["curl or the smoke script"]) -->|"POST /v1/ask"| api["FastAPI app<br/>src/hrbot/api/app.py"]
  api --> who["Principal<br/>demo user when ENV is not azure"]
  who --> mem[("Conversation memory<br/>in process, per principal and conversation")]
  api --> ret["Retrieve<br/>top 5 by cosine, then the relevance threshold"]
  ret --> store[("SQLite index<br/>data/index/hr-stub.sqlite")]
  ret --> ans["Answer<br/>prompt with documents and n markers"]
  ans -->|"no passages: no model call"| idk["I don't know."]
  ans --> prov["Provider interface"]
  prov --> stub["Stub provider<br/>offline, deterministic"]
  ans --> cite["Resolve n markers to citations"]
  cite --> resp["JSON response<br/>answer, citations, conversation_id, trace if debug"]
  idk --> resp
  ing["hrbot ingest data/corpus"] -->|"chunks and vectors"| store
```

The index is built by `hrbot ingest` before the app starts. The app opens it read-only.

### What stages 2 and 3 add

The diagram above is the stage 1 path. It is still the path of `mode: rag`, with these parts added around it.

| Stage | Part | Where |
|---|---|---|
| 2 | Guardrails: injection rules, an HR-topic gate, a check on retrieved passages, PII redaction | `src/hrbot/guardrails/` |
| 2 | The Azure OpenAI provider, with no API key | `src/hrbot/providers/azure_openai.py` |
| 2 | An eval harness with a question set, a judge and reports | `src/hrbot/eval/`, `eval/`, `scripts/check_eval.py` |
| 2 | Telemetry export of the request trace | `src/hrbot/telemetry/otel.py` |
| 2 | A container image, Terraform and the deployment with Entra authentication | `Dockerfile`, `infra/`, `.github/workflows/deploy.yml` |
| 2 | CI gates and scanners | `.github/workflows/ci.yml`, `scripts/check_workflows.sh` |
| 3 | The agent loop behind `mode: agentic`: multi-hop retrieval and a mock leave-balance tool | `src/hrbot/agent/` |
| 3 | The generated results chapter and the documentation tests | `scripts/gen_results.py`, `scripts/doccheck.py` |

## Repository layout

The paths of the stage 1 core. The paths that stages 2 and 3 added are in the table above.

| Path | Purpose |
|---|---|
| `src/hrbot/config.py` | Settings, read from the environment or `.env` |
| `src/hrbot/providers/` | The provider interface (`base.py`) and the stub (`stub.py`) |
| `src/hrbot/ingest/` | Markdown and PDF parsing, chunking, the ingest pipeline |
| `src/hrbot/index/store.py` | The SQLite vector store (exact cosine search with numpy) |
| `src/hrbot/rag/` | Retrieval, answering, and the prompt `prompts/answer_v1.md` |
| `src/hrbot/memory/conversation.py` | Bounded in-process conversation memory |
| `src/hrbot/telemetry/trace.py` | The `Trace` model returned with `debug: true` |
| `src/hrbot/api/` | The FastAPI app (`app.py`) and the caller's identity (`principal.py`) |
| `src/hrbot/cli.py` | The `hrbot` command (`hrbot ingest`; `hrbot eval` and `hrbot domain-check` from stage 2) |
| `data/corpus/` | The synthetic HR corpus: Markdown and PDF files. `data/corpus/_planted/` holds test documents and is skipped by ingest |
| `data/mock_hr/employees.json` | Synthetic employee records (read by the leave-balance tool of stage 3) |
| `eval/sets/v1.jsonl` | The eval question set (used from stage 2) |
| `tests/` | Unit and integration tests |
| `scripts/smoke_local.sh` | The local smoke check behind `make smoke-local` |
| `scripts/check_workflows.sh`, `scripts/check_data.py` | Repository checks |
| `docs/` | These chapters and `doctest.yaml`, the manifest of documented commands |
| `Makefile` | `make run`, `test`, `lint`, `ingest`, `smoke-local` and the other targets |
| `.env.example` | Placeholders for the settings (no secrets) |
| `specs/001-llm-landing-lab/` | The spec, plan and tasks this repository is built from |

## The provider interface

Everything that talks to a model goes through two small interfaces in `src/hrbot/providers/base.py`:

- `EmbeddingProvider.embed(texts)` returns one vector per text.
- `ChatProvider.complete(messages, tools=None, temperature=None)` returns an answer, or the tool calls the model asked for.

An index records the provider id, the embedding model and the vector dimension. Opening it with another provider
fails with an error. Each provider has its own index file, `data/index/hr-<provider>.sqlite`.

There are two implementations. The stub needs no network and no account, so the tests, CI and the smoke check
run offline and give the same result every time. `PROVIDER=azure` selects the Azure OpenAI provider of stage 2;
it needs `AZURE_OPENAI_ENDPOINT` and an identity that holds the role "Cognitive Services OpenAI User" on the
account (see [02-hardening.md](02-hardening.md#commands)).

The stub is not a model. See [What the stub does and does not show](01-basic-rag.md#what-the-stub-does-and-does-not-show).

## Settings

Settings come from environment variables (upper case) or a `.env` file. None of them is a secret. Defaults are
those in `src/hrbot/config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `ENV` | `local` | `azure` turns on the principal header and hides the API docs; anything else is local |
| `PROVIDER` | `stub` | `stub` or `azure` |
| `AZURE_OPENAI_ENDPOINT` | unset | Azure OpenAI endpoint (used from stage 2) |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | `chat` | Chat deployment name (used from stage 2) |
| `AZURE_OPENAI_EMBED_DEPLOYMENT` | `embed` | Embedding deployment name (used from stage 2) |
| `AZURE_CLIENT_ID` | unset | Managed identity client id (used from stage 2) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | unset | Telemetry export target (used from stage 2) |
| `INDEX_PATH` | `data/index/hr-<provider>.sqlite` | The index file |
| `RELEVANCE_THRESHOLD` | `0.10` for the stub, `0.35` for Azure | Passages scoring below this are dropped |
| `DOMAIN_THRESHOLD` | `0.16` for the stub, `0.40` for Azure | Threshold of the HR-domain check (used from stage 2) |
| `TEMPERATURE` | `0.0` | Chat temperature; not sent to Azure |
| `MEMORY_MAX_TURNS` | `6` | Messages kept per conversation |
| `AGENT_MAX_STEPS` | `6` | Step cap of the agent loop (used from stage 3) |
| `DEMO_PRINCIPAL_ID` | `demo-user` | The caller's id when `ENV` is not `azure` |
| `DEMO_EMPLOYEE_ID` | `E-1001` | The demo caller's employee id (used from stage 3) |
