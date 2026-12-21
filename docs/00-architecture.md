# 00. Architecture

This lab builds one HR assistant, `hrbot`, in three stages. Each stage is a git tag with a matching chapter.
The assistant answers questions about a synthetic HR corpus. It cites the passages it used, and it says
"I don't know." when the corpus does not hold the answer.

| Stage | What it adds | Chapter |
|---|---|---|
| 1 | Basic RAG: ingest, retrieve, grounded answer with citations, conversation memory, a request trace | [01-basic-rag.md](01-basic-rag.md) |
| 2 | Production hardening: guardrails, an eval harness, telemetry export, CI gates, Azure | not written yet |
| 3 | Agentic RAG: a tool-calling loop with multi-hop retrieval | not written yet |

Only stage 1 exists in this repository today. Everything below describes stage 1 unless a section says
otherwise.

## Perceive, reason, remember, act

The code is organised around four verbs. Here is where each one lives today.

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

### What later stages add

These parts are planned and are not in the code yet.

- Guardrails: input checks for prompt injection and off-topic questions, and a check on retrieved passages.
- An eval harness with a question set, a judge and reports.
- Telemetry export: the trace model exists, but nothing is sent anywhere.
- Azure: an Azure OpenAI provider, a container image, Terraform and a deployment with Entra authentication.
- The agent loop: `mode: agentic`, multi-hop retrieval and a mock HR tool. Today `mode: agentic` returns 422.

## Repository layout

Only paths that exist today.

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
| `src/hrbot/cli.py` | The `hrbot` command (`hrbot ingest`) |
| `data/corpus/` | The synthetic HR corpus: Markdown and PDF files. `data/corpus/_planted/` holds test documents and is skipped by ingest |
| `data/mock_hr/employees.json` | Synthetic employee records (not used in stage 1) |
| `eval/sets/v1.jsonl` | The eval question set (not used in stage 1) |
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

Stage 1 has one implementation: the stub. It needs no network and no account, so every command in this
repository runs offline and gives the same result every time. That is why tests, CI and the smoke check use it.
Setting `PROVIDER=azure` is accepted by the settings but is not available yet: `hrbot ingest` stops with the
message `PROVIDER=azure is not available yet; use PROVIDER=stub`.

The stub is not a model. See [What the stub does and does not show](01-basic-rag.md#what-the-stub-does-and-does-not-show).

## Settings

Settings come from environment variables (upper case) or a `.env` file. None of them is a secret. Defaults are
those in `src/hrbot/config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `ENV` | `local` | `azure` turns on the principal header and hides the API docs; anything else is local |
| `PROVIDER` | `stub` | `stub` or `azure` (`azure` is not available yet) |
| `AZURE_OPENAI_ENDPOINT` | unset | Azure OpenAI endpoint (unused in stage 1) |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | `chat` | Chat deployment name (unused in stage 1) |
| `AZURE_OPENAI_EMBED_DEPLOYMENT` | `embed` | Embedding deployment name (unused in stage 1) |
| `AZURE_CLIENT_ID` | unset | Managed identity client id (unused in stage 1) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | unset | Telemetry export target (unused in stage 1) |
| `INDEX_PATH` | `data/index/hr-<provider>.sqlite` | The index file |
| `RELEVANCE_THRESHOLD` | `0.10` for the stub, `0.35` for Azure | Passages scoring below this are dropped |
| `DOMAIN_THRESHOLD` | `0.16` for the stub, `0.40` for Azure | Threshold of the HR-domain check (unused in stage 1) |
| `TEMPERATURE` | `0.0` | Chat temperature; not sent to Azure |
| `MEMORY_MAX_TURNS` | `6` | Messages kept per conversation |
| `AGENT_MAX_STEPS` | `6` | Step cap of the agent loop (unused in stage 1) |
| `DEMO_PRINCIPAL_ID` | `demo-user` | The caller's id when `ENV` is not `azure` |
| `DEMO_EMPLOYEE_ID` | `E-1001` | The demo caller's employee id (unused in stage 1) |
