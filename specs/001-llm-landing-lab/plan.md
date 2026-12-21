# Plan: LLM Landing Lab

> seq: 001 · llm-landing-lab · phase: plan · 2026-11-09, revised 2026-12-04, 2026-12-06, 2026-12-07 and 2026-12-21 (D-026, R-20) · inputs:
> spec.md, research.md (R-01..R-20), D-001..D-004, analysis/cross-artifact-analysis-2026-12-04.md,
> analysis/cross-artifact-analysis-2026-12-04-2.md and analysis/cross-artifact-analysis-2026-12-06.md
> plan decisions: D-005 models (R-01/R-02) · D-006 vector index (R-03) · D-007 agent + eval hand-rolled (R-07/R-08) ·
> D-008 GHCR registry (R-06) · D-009 guardrails fail-closed (R-09) · D-010 CI pins + scanners (R-11/R-12) ·
> D-012 identities, state, two-step apply (R-10/R-15; supersedes D-011) · D-013 deploy gate (R-11/R-12) ·
> D-014 memory keyed by principal · D-016 one PR per stage · D-017 teardown with purge, rehearsed (supersedes
> D-015) · D-018 deploy pipeline corrections (corrects D-012, D-013) · D-019 verification.md · D-020 HR-domain
> gate · D-021 scanner exceptions · D-022 corrections after analysis 3 (corrects D-008, D-012, D-019) ·
> D-026 corrections after the first Azure deployment (corrects D-008, D-012; R-20)
>
> **This file and research.md are frozen once the plan phase is complete.** Tasks that verify a fact write the
> result to [verification.md](verification.md), never here (R-18). A result that has no fallback named in
> research.md is a design change: the task stops and the plan phase is reopened.

## Summary

A Python 3.12 FastAPI service (`hrbot`) answers HR questions from a synthetic corpus. Stage 1 is single-shot RAG
over an embedded SQLite vector index. Stage 2 adds guardrails, an eval harness, telemetry, CI with fail-closed
scanners, and Terraform on Azure (Container Apps consumption, Azure OpenAI via managed identity, Entra-authenticated
public ingress). Stage 3 adds a hand-rolled agent loop with multi-hop retrieval and a mock HR tool. Every stage
runs offline against a stub provider, so readers and CI need no Azure account; `PROVIDER=azure` switches to
Azure OpenAI. Each stage is a git tag with a matching tutorial chapter.

## Architecture <!-- Source: spec.md#FR-003, spec.md#FR-006, spec.md#FR-010, spec.md#FR-016 -->

```mermaid
flowchart LR
  user([Employee / curl]) -->|Bearer token| auth[Container Apps built-in auth<br/>Entra ID · Return401]
  auth --> api[FastAPI /v1/ask]
  subgraph hrbot container
    api --> gin[Input guardrails<br/>injection · domain]
    gin --> mode{mode}
    mode -->|rag| rag[RAG: retrieve → answer]
    mode -->|agentic| agent[Agent loop<br/>plan · hop · tool · synthesize]
    agent --> rag
    agent --> tool[Tool registry<br/>leave_balance]
    rag --> store[(SQLite index<br/>baked in image)]
    rag --> gpass[Passage guardrail<br/>drop injected chunks]
    rag --> prov[Provider interface]
    agent --> prov
    api --> mem[Conversation memory<br/>bounded, in-process]
    api --> tel[Trace + OTel<br/>PII redaction]
  end
  prov -->|Azure: MI token| aoai[Azure OpenAI<br/>gpt-5.4-mini · text-embedding-3-small<br/>content filter + doc attack detection]
  prov -.->|tests / make run| stub[Stub provider<br/>deterministic]
  tool --> mock[(mock_hr/employees.json<br/>synthetic)]
  tel --> ai[App Insights → Log Analytics<br/>daily cap 0.1 GB]
```

Perceive = `ingest/` + input guardrails; Reason = `rag/` + `agent/`; Remember = `memory/` + `index/`;
Act = API response + `agent/tools/`.

## Repository layout <!-- Source: spec.md#FR-001..FR-019 -->

Code sits at the repo root (CLAUDE.md).

| Path | Purpose | FRs |
|---|---|---|
| `pyproject.toml`, `uv.lock`, `.python-version` | uv project, Python 3.12, locked deps (R-13) | NFR-004 |
| `Makefile` | `help doctor setup gitleaks run ingest eval domain-check test lint shellcheck scan smoke-local tf-init tf-plan deploy teardown doccheck`; `doctor` checks that `uv`, `docker`, `jq`, `gh`, `az` and `terraform` (≥ 1.6) are on the path; `shellcheck` runs ShellCheck over `scripts/*.sh` and `yq` (used by `scripts/check_workflows.sh`) runs from a container image, both pinned by digest, so neither tool has to be installed; `scan` = gitleaks, OSV-Scanner, hadolint, Trivy config and image from container images pinned by digest (R-12); `smoke-local` = `scripts/smoke_local.sh`; `deploy` = `gh workflow run deploy.yml --ref main` (R-11) | FR-015 |
| `.gitignore` | adds `data/index/`, `eval/reports/*` except `latest-*.json` and `latest-*.md`, `*.tfplan`, `plan.json` | NFR-001 |
| `.env.example` | placeholders only (`PROVIDER=stub`, `ENV=local`, `AZURE_OPENAI_ENDPOINT=https://<name>.openai.azure.com/openai/v1/`, `AZURE_OPENAI_CHAT_DEPLOYMENT=chat`, `AZURE_OPENAI_EMBED_DEPLOYMENT=embed`, `AZURE_CLIENT_ID=`) | NFR-001 |
| `src/hrbot/config.py` | pydantic-settings config; no secrets fields. The settings are the seven variables of § Azure resources "Runtime settings" plus the ones in "Other settings" below it | FR-016 |
| `src/hrbot/providers/{base,stub,azure_openai}.py` | `ChatProvider` / `EmbeddingProvider` protocols; stub (hash-embedding + extractive answer); Azure (v1 API, MI token provider, content-filter mapping) | FR-016, FR-010 |
| `src/hrbot/ingest/{parse,chunk,pipeline}.py`, `src/hrbot/cli.py` | Markdown + PDF (pypdf) parse, heading-aware chunking, content-hash keys; `hrbot ingest` | FR-001, FR-002 |
| `src/hrbot/index/store.py` | `VectorStore` protocol + `SqliteVectorStore` (exact cosine, numpy) | FR-001, FR-002 |
| `src/hrbot/rag/{retrieve,answer}.py`, `src/hrbot/rag/prompts/answer_v1.md` | top-k retrieval with relevance threshold, grounded answer + citations, "I don't know" path | FR-003, FR-004 |
| `src/hrbot/memory/conversation.py` | per-conversation bounded deque, LRU-evicted, TTL | FR-005 |
| `src/hrbot/agent/{loop,planner}.py`, `src/hrbot/agent/prompts/planner_v1.md`, `src/hrbot/agent/tools/{registry,leave_balance}.py` | tool-calling loop capped by `AGENT_MAX_STEPS`; mock HR tool | FR-006, FR-007 |
| `src/hrbot/guardrails/{injection,domain,pii}.py`, `src/hrbot/guardrails/hr_keywords_v1.txt` | detector rules (versioned), HR-domain gate and its keyword list, PII redaction | FR-010 |
| `src/hrbot/telemetry/{trace,otel}.py` | per-request `Trace` model; OTel export when `APPLICATIONINSIGHTS_CONNECTION_STRING` set | FR-008, NFR-006 |
| `src/hrbot/api/{app,principal}.py` | `POST /v1/ask`, `GET /healthz`; `principal.py`: with `ENV=azure` the principal comes from `X-MS-CLIENT-PRINCIPAL` only, and a missing or unparsable header is a 401 from the app (never the demo principal); with any other `ENV` the header is ignored and the demo principal is returned | FR-003, FR-008, FR-011 |
| `src/hrbot/eval/{runner,metrics,judge,report,domain}.py`, `src/hrbot/eval/prompts/judge_v1.md` | `hrbot eval --mode rag\|agentic`; JSON + Markdown reports; `hrbot domain-check` (§ Guardrails) | FR-009, FR-010, NFR-008 |
| `data/corpus/` | ~30 synthetic HR policies (`.md`) + 3 `.pdf`; `data/corpus/_planted/` holds injection test docs; the ingest walk skips it (§ Ingest), so it is never in a default index | FR-012, SC-005 |
| `data/mock_hr/employees.json` | synthetic employees | FR-007, FR-012 |
| `eval/sets/v1.jsonl`, `eval/sets/domain-v1.jsonl`, `eval/baselines.json`, `eval/reports/` | eval set (≈ 30 single-hop, ≈ 20 multi-hop, 10 of them marked `dev`); domain set (12 off-topic, 12 on-topic, half `dev`); stub baseline; reports (only the Azure `latest-*` files are committed) | FR-009, FR-010 |
| `tests/{unit,integration,injection,iac}/` | pytest suites; `tests/iac/` holds the plan assertions and two hand-written fixtures with all-zero ids (`fixtures/platform.json`, `fixtures/app.json`) | all |
| `Dockerfile`, `.dockerignore` | multi-stage, non-root (R-06) | NFR-002 |
| `infra/platform/`, `infra/app/`, `infra/fallbacks.txt`, `infra/public-ids.txt` | two Terraform root modules (below), each with its `.terraform.lock.hcl`; the fallback list (§ Azure resources "Fallback switch"); the public ids (R-18) | FR-013 |
| `scripts/{bootstrap,teardown,smoke,smoke_local,protect,check_workflows,check_ci}.sh`, `scripts/{check_data,check_eval,gen_results,doccheck}.py` | one-time Azure bootstrap, teardown, deployed smoke check, local smoke check, ruleset and environment setup, workflow and pin check, CI-run check; data check, eval thresholds, results chapter, doc tests | FR-015, FR-019, SC-007, SC-011 |
| `.trivyignore`, `osv-scanner.toml` | scanner exceptions: one entry per finding, each with a reason and an expiry (§ Security controls "Scanner exceptions", D-021) | NFR-003 |
| `specs/001-llm-landing-lab/verification.md` | results of the verification tasks (T005, T006, T011, T041, and T043 for the teardown evidence): one row per assumption or value, with status, date and source. Not a plan artefact, so it is not hashed (R-18) | — |
| `docs/00-architecture.md` .. `docs/04-results.md`, `docs/doctest.yaml` | tutorial chapters + command manifest | FR-017 |
| `.github/workflows/{ci,deploy,stages,secrets}.yml` | PR gates, deploy, tag checks, secret scan | FR-014, SC-007, SC-012 |

Data shapes are in [data-model.md](data-model.md); the HTTP contract is in [contracts/api.md](contracts/api.md).

## Components

### Provider interface <!-- Source: spec.md#FR-016 -->

`ChatProvider.complete(messages, tools=None) -> ChatResult` and `EmbeddingProvider.embed(texts) -> ndarray`.
- **Stub**: embeddings are a deterministic hashed bag-of-words (dimension 256, L2-normalized); chat returns an
  extractive answer from the passages in the prompt, and for tool-enabled calls follows a scripted planner
  keyed on the question so agent tests are deterministic. When the prompt is the judge prompt (it carries a
  `JUDGE` marker line) the stub returns well-formed scores from token overlap between answer and expected
  answer, so the stub smoke eval never hits the malformed-score error. Used by `make run`, tests and CI.
- **Azure** (R-01, R-02; the client construction is the snippet in R-02 and is not repeated here). Maps HTTP 400 `content_filter`, `finish_reason == "content_filter"` and
  `content_filter_error` to `GuardrailRefusal` (fail-closed, R-09). Records `model` and token usage into the trace.
- The index stores the embedding provider id and dimension; querying with a different provider fails loudly.
  Each provider has its own index file, `data/index/hr-<provider>.sqlite` (`hr-stub.sqlite`, `hr-azure.sqlite`;
  setting `INDEX_PATH`), so a stub ingest never reuses Azure vectors and the reverse.

### Ingest <!-- Source: spec.md#FR-001, spec.md#FR-002, spec.md#US2 -->

`hrbot ingest data/corpus` (the index path defaults to `data/index/hr-<provider>.sqlite`; `--index` overrides it). Parse `.md` (front-matter title) and `.pdf` (pypdf
text), chunk on headings to ≤ 3,200 characters (about 800 tokens at 4 characters per token) with 100-character
overlap, key each chunk by `sha256(document_id || '\n' || ordinal || '\n' || text)` (same formula as
data-model.md; the ordinal keeps two identical chunks in one document apart). Upsert: unchanged hashes are skipped, chunks of a changed document are replaced,
documents removed from disk are deleted. Prints `added/unchanged/removed` counts (used by SC-002's test).

**Skipped directories (M16).** The walk skips every directory below the corpus root whose name starts with `_`.
`data/corpus/_planted/` is therefore never part of `hrbot ingest data/corpus`: not in the stub index, the Azure
index or the image. The rule applies to directories below the root, not to the root itself, so the injection
tests ingest the planted documents by giving `data/corpus/_planted` as the root of a temporary index. No chunk
of a default index has a document id that starts with `_`.

### RAG <!-- Source: spec.md#FR-003, spec.md#FR-004, spec.md#US1 -->

Retrieve top-k (default 5) by cosine; drop chunks below `RELEVANCE_THRESHOLD`. The default is set per provider
in `config.py`: tuned on the 10 `dev` cases of the eval set only (stub in T020, Azure in T044), which are left
out of every reported metric. Until T044 the Azure default is `0.0`, which drops nothing (top-k still bounds the
passages), so the first deploy's smoke check can return citations; T044 replaces it with the tuned value. The
stub starts at `0.10` in T008. T013 has two anchor tests for it: the parental-leave question keeps at least one
citation, and "What is the boiling point of tungsten?" gets "I don't know". If the two do not both pass at
`0.10`, T014 moves the value in steps of `0.05` until they do; T020 replaces it with the value tuned on `dev`. When the conversation has earlier turns, the previous user question is appended
to the retrieval query (D-014). The passage guardrail removes injected chunks. If nothing remains → fixed
"I don't know" answer with zero citations, **no LLM call**. Otherwise the answer prompt (`answer_v1.md`) carries the
prior turns from memory as conversation history, wraps passages in document delimiters (R-09) and requires `[n]` citation markers; markers are resolved to
`{document_id, chunk_id, snippet}`; an answer with no valid marker is replaced by the "I don't know" answer.

### Conversation memory <!-- Source: spec.md#FR-005 -->

In-process `dict[(principal_id, conversation_id), deque(maxlen=MEMORY_MAX_TURNS)]` (default 6), LRU-capped at
1,000 conversations, 30-minute TTL (D-014). `principal_id` is the caller's Entra object id in Azure and the fixed
`DEMO_PRINCIPAL_ID` locally, so a caller who sends someone else's `conversation_id` starts an empty
conversation. Stored turns are PII-redacted and pass the injection detector before they re-enter a prompt. Lost on scale-to-zero by design (documented in
`docs/02`); `maxReplicas = 1` keeps it consistent (R-04).

### Agent loop <!-- Source: spec.md#FR-006, spec.md#FR-007, spec.md#US3 -->

`mode=agentic`: the model gets two tools, `search_hr_docs(query)` (wraps RAG retrieval and returns passages
with ids) and `get_leave_balance(leave_type)` (mock HR). The loop runs until the model answers or
`AGENT_MAX_STEPS` (default 6) is hit, then forces a synthesis turn. Each step is a `TraceStep`. Every tool result
passes the passage guardrail before it re-enters the context. Citations are the union of chunk ids the final
answer references. Until the loop exists (T033, stage 3) a request with `mode=agentic` gets 422 with the detail
`agentic mode is not available in this stage`; `stage-1` and `stage-2` behave that way.

**Mock HR identity.** `get_leave_balance` takes **no employee argument**: the employee is resolved server-side
from the authenticated principal (`oid` → stable index into the synthetic set; local runs use
`DEMO_EMPLOYEE_ID`). The model cannot ask for someone else's balance. The principal comes from
`api/principal.py`, which trusts `X-MS-CLIENT-PRINCIPAL` only when `ENV=azure` (where the auth sidecar sets it,
A-012) and ignores the header everywhere else.

**No principal in Azure (L40).** With `ENV=azure`, a request whose header is missing, is not valid base64 JSON
or carries no object id gets **401** from the app with `{"detail":"unauthenticated"}`. The app never falls back
to the demo principal in Azure: that would give every caller one conversation store and one employee. Built-in
auth normally stops such a request first; this is the second, fail-closed layer.

### Guardrails <!-- Source: spec.md#FR-010, spec.md#US6, spec.md#SC-005 -->

- `injection.py`: versioned rule set (instruction-override phrases, role-play/system-prompt exfiltration,
  delimiter breaking, encoded payload markers). Applied to the question (refuse) and to each passage/tool result
  (drop and log `guardrail.passage_dropped`).
- `domain.py`: HR-topic gate (D-020). A question is refused as `off_topic` only when **both** signals miss:
  1. it contains no term of `hr_keywords_v1.txt` (case-insensitive, whole words and listed phrases), and
  2. the cosine similarity between its embedding and the corpus centroid is below `DOMAIN_THRESHOLD`.
  The centroid is the L2-normalized mean of the chunk embeddings, computed once when the index is loaded. The
  keyword check runs first, so a question with a keyword never depends on the threshold. The question embedding
  is the one retrieval uses (one embedding call per request). A question that passes the gate and finds no
  passage above `RELEVANCE_THRESHOLD` still gets "I don't know", so the gate is not the only restriction.
  `DOMAIN_THRESHOLD` is a per-provider default in `config.py`. The stub value is tuned in T023. The Azure value
  starts at `-1.0`, which means the similarity signal never refuses, and T044 replaces it with the tuned value.
  - **Domain set.** `eval/sets/domain-v1.jsonl` (data-model.md): 12 off-topic questions and 12 on-topic
    questions written without any term of the keyword list, so they exercise the similarity signal; 6 of each
    are `dev`, 6 are `test`. `scripts/check_data.py` checks the counts and that no on-topic case contains a
    keyword.
  - **Tuning.** On the `dev` half: the largest threshold at which no on-topic `dev` question is refused.
  - **Check.** `hrbot domain-check` runs the `test` half through the rag pipeline in process and writes
    `<out>/latest-domain.json` with, per label, how many questions were `refused`, got "I don't know" (`idk`)
    or were `answered`. `scripts/check_eval.py --domain <report> --max-on-topic-refused 0
    --max-off-topic-answered 0 --min-off-topic-refused 0.5` must pass: on the stub in the test suite and in
    `make domain-check` (T023), on Azure in T044, where `eval/reports/latest-domain.json` is committed. If no
    Azure threshold passes, T044 stops and the plan phase is reopened.
  - **Eval reports.** Every case of an eval report carries `refused` and `refusal_code`.
    `check_eval.py --max-refused 0` fails a report in which a `test` case of the eval set was refused; it is
    part of the smoke eval and of the SC-003 checks in T044 and T034.
- `pii.py`: redacts emails, phone numbers, national-ID-like and card-like patterns from logs, traces and memory.
- Platform layer: content filter with document attack detection on the chat deployment (R-09).
- Refusals return HTTP 200 with `refused: true` and a reason code; they are logged without the raw question.

### Telemetry <!-- Source: spec.md#FR-008, spec.md#NFR-006 -->

Every request builds a `Trace` (steps, retrieved chunk ids, tool calls, token usage, latency). `debug=true` in
the request returns it; it is always emitted as an OTel span tree plus one JSON log line, after PII redaction.
`/healthz` reports index loaded, chunk count, provider reachable (Azure: a cached token fetch, no model call).

### Evaluation <!-- Source: spec.md#FR-009, spec.md#NFR-008, spec.md#SC-003, spec.md#SC-004 -->

`hrbot eval --mode rag|agentic --set eval/sets/v1.jsonl [--subset single|multi] [--limit N]`. Metrics per case:
`retrieval_hit` (any expected source in retrieved ids), `groundedness` and `correctness` (judge_v1, 0–1).
Report `<out>/<run_id>.json` (schema in data-model.md) + `.md`, and a copy as `<out>/latest-<mode>.json` and
`.md`. Header records model ids, prompt versions (answer, judge, planner), corpus hash (sha256 over sorted chunk
hashes), eval-set version, git SHA. Metrics cover the `test` cases only; the 10 `dev` cases exist for threshold
tuning.

- `--out` defaults to `eval/reports/` for `PROVIDER=azure` and to `eval/reports/stub/` for the stub, so a stub
  run never overwrites the Azure numbers.
- Committed: `eval/reports/latest-rag.{json,md}` and `latest-agentic.{json,md}` from the Azure runs. Everything
  else under `eval/reports/` is ignored by git.
- `scripts/check_eval.py` asserts thresholds: `--schema-only`, `--min-hit`, `--compare`, and `--max-p95-ms`
  (8000 for rag, 25000 for agentic, NFR-007). The stub baseline for the CI smoke eval is measured in T020 and
  stored in `eval/baselines.json`.
- The Azure eval is run by the owner locally after `az login` (R-15 eval principal):
  `make ingest PROVIDER=azure` then `make eval MODE=… PROVIDER=azure`.
- `scripts/gen_results.py` builds `docs/04-results.md` from the committed `latest-*` reports (FR-019).
- **What the latency is.** The eval calls the pipeline in process on the owner's machine. `latency_ms` is the
  time from the question to the final answer, including every Azure OpenAI call and excluding ingress, built-in
  auth and cold start. NFR-007 is checked on that number, and the report and `docs/02` say so.
- **Sampling.** One setting, `TEMPERATURE` (default `0`), is used by answer, planner and judge calls in both
  `/v1/ask` and the eval, so the reports measure the configuration the deployed app runs (A-031; if the model
  rejects the parameter it is omitted in both paths). The report header records the value used
  (`params.temperature`: `0` or `"default"`).
  No seed is set. Each report shows the case count per subset; `docs/03` states that the multi-hop comparison
  (SC-004) rests on about 15 test cases.
- **Re-runs.** T034 runs `MODE=rag` again and replaces `latest-rag.*`. It repeats the SC-003 and rag p95 checks
  on the new report. `docs/02` labels its numbers "as measured at tag `stage-2`"; `docs/04` is always generated
  from the current reports.

## Azure resources <!-- Source: spec.md#FR-013, D-002, D-003 -->

All in **`rg-stf-llm-landing-lab`**, **eastus2**, tags `project=llm-landing-lab`, `spec=001`,
`owner=cjsy2001` (the repo owner's GitHub handle, already public in the image name; overridable with
`--owner` in bootstrap and `var.owner` in Terraform), `product_line=central` and `environment=development`
(required by tag policies on a subscription the owner may use; overridable with `--product-line` and
`--environment` in bootstrap and the Terraform variables of the same names; D-026, R-20). "The five tags" below
means these five. Terraform puts a shared `local.tags` on every resource,
and bootstrap tags everything it creates, so the SC-008 check passes on bootstrap resources too. `<sfx>` is
`substr(sha1(<resource group id>), 0, 6)` (R-10). The "By" column says what creates the resource.

| Resource | Name | By | Config |
|---|---|---|---|
| Resource group | `rg-stf-llm-landing-lab` | bootstrap | holds state too |
| Storage account + container | `stllmlabtf<sfx>` / `tfstate` | bootstrap | Standard LRS, shared-key access off, Entra auth only; blobs `platform.tfstate`, `app.tfstate` |
| Managed identity | `id-llmlab-deploy` | bootstrap | federated credential with the immutable subject `repo:OWNER@<owner id>/REPO@<repo id>:environment:azure-prod` (R-20); Contributor and constrained RBAC Administrator on the RG, Storage Blob Data Contributor on the `tfstate` container (R-15) |
| Budget | `budget-llmlab` | bootstrap | $10/month alert on the RG, sent to the address given with `--alert-email` (never committed; `--no-budget` skips the budget). Created with `az rest` on `Microsoft.Consumption/budgets`, whose notifications take contact emails (A-033) |
| Entra app | `llmlab-api` | bootstrap | identifier URI `api://<app client id>` (A-024); scope `ask`; Azure CLI pre-authorized (A-020); bootstrap also creates the app's service principal in the tenant (A-032). Not an Azure resource, so it has no tags and is deleted by teardown |
| Azure OpenAI | `oai-llmlab-<sfx>` | `infra/platform` | `kind=OpenAI`, `local_auth_enabled=false`, `custom_subdomain_name`, public network on |
| Deployment | `chat` | `infra/platform` | gpt-5.4-mini 2026-03-17, GlobalStandard, `var.chat_capacity` (default 30 = 30k TPM, lowered in T006 if the quota is smaller), `NoAutoUpgrade`, custom RAI policy |
| Deployment | `embed` | `infra/platform` | text-embedding-3-small v1, GlobalStandard, `var.embed_capacity` (default 100), `NoAutoUpgrade` |
| RAI policy | `llmlab-filter` | `infra/platform` | defaults + document (indirect) attack detection on (A-009) |
| Log Analytics | `log-llmlab` | `infra/platform` | PerGB2018, 30-day retention, `daily_quota_gb = 0.1` |
| App Insights | `appi-llmlab` | `infra/platform` | workspace-based |
| Alert rule | `Failure Anomalies - appi-llmlab` | Azure, by itself | generated some minutes after Application Insights is created; not managed or disabled by Terraform; `scripts/tag_generated.sh` copies the resource group's tags onto it after each apply (A-023 failed; D-026, R-20) |
| Container Apps env | `cae-llmlab` | `infra/platform` | consumption only, logs → `log-llmlab` |
| Managed identity | `id-llmlab-app` | `infra/platform` | Cognitive Services OpenAI User on `oai-llmlab-<sfx>` |
| Role assignments | — | `infra/platform` | Cognitive Services OpenAI User on the account for `id-llmlab-deploy` and, when `var.eval_principal_object_id` is set, for the owner (D-012) |
| Container App | `ca-llmlab-api` | `infra/app` | image `ghcr.io/cjsy2001/llm-landing-lab@sha256:…` (`var.image_digest`), 0.5 vCPU/1 GiB, min 0 / max 1, ingress external :8000, user-assigned `id-llmlab-app`, environment variables per "Runtime settings" below |
| Auth config | `current` | `infra/app` | Entra provider, tenant issuer, `allowedAudiences = [api://<app client id>]`, `allowedApplications` = deploy identity + Azure CLI (A-019, A-020), `Return401`, `/healthz` excluded (azapi, A-015) |

**Runtime settings (M15).** The container app sets exactly these environment variables. None is a secret
(A-029 for the connection string).

| Variable | Value in Azure | Source in `infra/app` | Local default |
|---|---|---|---|
| `ENV` | `azure` | literal | `local` |
| `PROVIDER` | `azure` | literal | `stub` |
| `AZURE_OPENAI_ENDPOINT` | `https://oai-llmlab-<sfx>.openai.azure.com/openai/v1/` | built from the account name (data source on the OpenAI account) | unset |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | `chat` | literal | `chat` |
| `AZURE_OPENAI_EMBED_DEPLOYMENT` | `embed` | literal | `embed` |
| `AZURE_CLIENT_ID` | client id of `id-llmlab-app` (R-02) | data source on the identity | unset (`DefaultAzureCredential`) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | from `appi-llmlab` | data source on App Insights | unset (export off) |

`ENV=azure` is what turns on the principal header, conversation isolation by Entra object id and the
leave-balance binding, and turns off `/openapi.json`. It is therefore checked three times: an IaC assertion on
the `infra/app` plan (`ENV=azure` and `PROVIDER=azure` on the container), `/healthz` reporting
`"env":"azure","provider":"azure"`, and an authenticated `GET /openapi.json` returning 404, the last two in
`scripts/smoke.sh`. `infra/platform` exports the same value as the Terraform output `openai_endpoint`: the full
v1 base URL, `https://oai-llmlab-<sfx>.openai.azure.com/openai/v1/`, built from the account name so it is known
at plan time. It is not a bare hostname and not the account's `endpoint` attribute (L39).

**Other settings (L42).** Not set on the container app; the defaults in `config.py` apply in Azure and locally.

| Variable | Default | Used by |
|---|---|---|
| `INDEX_PATH` | `data/index/hr-<provider>.sqlite` | ingest, API |
| `RELEVANCE_THRESHOLD` | per provider: stub `0.10` until T020, Azure `0.0` until T044 (§ RAG) | retrieval |
| `DOMAIN_THRESHOLD` | per provider: stub set in T023, Azure `-1.0` until T044 (§ Guardrails) | domain gate |
| `TEMPERATURE` | `0` (§ Evaluation "Sampling") | answer, planner, judge |
| `MEMORY_MAX_TURNS` | `6` | conversation memory |
| `AGENT_MAX_STEPS` | `6` | agent loop |
| `DEMO_PRINCIPAL_ID` | `demo-user` | principal when `ENV` is not `azure` |
| `DEMO_EMPLOYEE_ID` | `E-1001` | leave-balance tool when `ENV` is not `azure` |

**Bootstrap** (`scripts/bootstrap.sh --alert-email <address> [--owner <alias>] [--no-budget] [--eval-principal <object id>] [--dry-run]`, run by
the owner, idempotent): creates the "bootstrap" rows above; the resource group, storage account and identity
carry the five tags (role assignments, federated credentials and the Entra app cannot be tagged, R-18). It then prints the values for the GitHub secrets `AZURE_CLIENT_ID`,
`AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `API_APP_CLIENT_ID` and, optionally, `EVAL_PRINCIPAL_OBJECT_ID`
(D-002: none of these is ever committed). It builds the federated credential subject from the owner id and the
repository id, which it reads from the GitHub API (R-20). It also prints where the GHCR package's visibility is
set, for the case that the `app` job cannot pull the image (A-022, R-20).

**Fallback switch (L37, L38, D-022).** The two fallbacks that change who creates a resource are selected by one
list, the committed file `infra/fallbacks.txt`: one value per line (`a014`, `a018`), `#` comments allowed,
no values by default. When verification.md marks A-014 or A-018 as failed, the task that writes the code
(T027 or T028) adds the value to the file, so the choice is visible in git. `scripts/bootstrap.sh` reads the
file. `deploy.yml` reads it in each job and passes it to both Terraform roots as `var.fallbacks` (a list of
strings) and to the plan assertions as one `--fallback <value>` per entry. Nothing else selects a fallback.

| Value | Bootstrap creates as well | `infra/platform` | `infra/app` | Plan assertions |
|---|---|---|---|---|
| `a018` | `id-llmlab-app`; Cognitive Services OpenAI User at RG scope for the app identity, the deploy identity and, with `--eval-principal`, the owner. The deploy identity gets no RBAC Administrator | reads `id-llmlab-app` as data; creates no role assignment | unchanged | platform: `id-llmlab-app` is not required as a resource and the role-assignment count must be 0 |
| `a014` | `id-llmlab-app`; ACR Basic `crllmlab<sfx>` (admin user off, tagged); AcrPull on the registry for the app identity and AcrPush on the registry for the deploy identity, assigned with the owner's own rights | reads `id-llmlab-app` as data; role assignments as normal | the container app pulls `crllmlab<sfx>.azurecr.io/llm-landing-lab@sha256:…` with `id-llmlab-app` | platform: `id-llmlab-app` is not required as a resource; app: the image reference still contains `@sha256:` |

In the `a014` fallback the `image` job pushes the same image to GHCR and, after `az acr login`, to the registry;
the two copies have one digest. `scan` still scans the GHCR copy by that digest, so it needs no Azure login,
and `app` deploys the registry copy by the same digest. Because bootstrap makes the AcrPull and AcrPush
assignments, the deploy identity's role constraint (Cognitive Services OpenAI User only) and the platform
assertion on role assignments do not change.

**Teardown** (`make teardown` → `scripts/teardown.sh [--dry-run]`, run by the owner with their own `az login`;
D-017, R-18). A deleted Azure OpenAI account blocks its name for 48 hours unless it is purged, and a
soft-deleted Log Analytics workspace reserves its name for 14 days, so `az group delete` alone would make the
next deploy fail. The script is idempotent (a step whose resource is already gone is skipped) and runs these
five steps in this order, the first two while the resource group still exists:

1. `az monitor log-analytics workspace delete -g rg-stf-llm-landing-lab -n log-llmlab --force true --yes`
   (permanent delete; releases the name).
2. Read the account name with `az cognitiveservices account list -g rg-stf-llm-landing-lab`, then
   `az cognitiveservices account delete` and `az cognitiveservices account purge -l eastus2 -g
   rg-stf-llm-landing-lab -n <name>` (A-025).
3. `az group delete -n rg-stf-llm-landing-lab --yes`.
4. Delete the `llmlab-api` app registration.
5. Checks: `az group exists -n rg-stf-llm-landing-lab` is `false` (SC-009), and
   `az cognitiveservices account list-deleted` lists no `oai-llmlab-` account.

`--dry-run` makes no Azure call and needs no login. It prints the commands of the five steps in order, with
`oai-llmlab-<sfx>` and `<app id>` as placeholders where a real run reads the name from Azure. If deleting an
account that still has deployments and a custom RAI policy is refused (A-034), step 2 first deletes the two
deployments and the policy.

The purge needs `Microsoft.CognitiveServices/locations/resourceGroups/deletedAccounts/delete`, which the owner
has through their own subscription role. No identity this project creates gets it, so teardown is never run by
the deploy identity. The README (from T027 on) and `docs/02` give the command, the idle cost and the note that a
re-deploy needs this script, not a bare `az group delete`. It is rehearsed once before `stage-2` (D-017):
teardown, checks, bootstrap again, new secret values, `make deploy`.

## Cost: idle month <!-- Source: spec.md#NFR-005, spec.md#SC-010 -->

No traffic, app scaled to zero, eastus2, pay-as-you-go. † = Retail Prices API (research.md preamble).

| Resource | Tier | Idle USD / month | Basis |
|---|---|---|---|
| Container Apps env + app | Consumption, min 0 | 0.00 | no charge at zero replicas; no env meter on consumption (R-04) |
| Built-in auth | — | 0.00 | none listed (A-011) |
| Azure OpenAI (2 deployments) | GlobalStandard | 0.00 | token-billed only; hosting fees apply to fine-tuned models (R-01, [manage costs](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/manage-costs)) |
| Log Analytics + App Insights | PerGB2018, cap 0.1 GB/day | 0.00 | within 5 GB/month free (R-14) |
| Storage (tfstate) | Standard LRS Hot | ≈ 0.01 | $0.0184/GB † + writes |
| Vector index | file in image | 0.00 | R-03 |
| Container registry | GHCR public | 0.00 | R-06 (fallback ACR Basic ≈ 5.07 †, A-014) |
| **Total** | | **≈ 0.01** (≤ 5.08 with ACR fallback) | target ≤ 30 (A-004) ✔ |

Active use: each request costs vCPU-seconds within the free grant for a lab's traffic, plus tokens
(embedding $0.02/1M; the chat price is recorded in verification.md by T005). A budget alert at $10/month on the RG is part of bootstrap.

## Security controls <!-- Source: spec.md#NFR-001, spec.md#NFR-002, spec.md#NFR-003, spec.md#NFR-004, .claude/rules/security.md -->

| Control | Implementation | Checked by |
|---|---|---|
| No secrets anywhere | MI for runtime, OIDC for CI, OpenAI keys disabled, `.env.example` placeholders, gitleaks hook + CI | `secrets.yml`; the platform plan assertion `local_auth_enabled = false` (deploy job 1) |
| Least privilege (Azure) | roles per R-15, all RG-, container- or resource-scoped | platform plan assertion on every role assignment (job 1); `scripts/smoke.sh` lists the assignments of `id-llmlab-app` and `id-llmlab-deploy` and fails if any scope is outside the RG |
| Least privilege (container) | UID 10001, no shell additions, no caps added. The image runs under `--read-only --cap-drop ALL --security-opt no-new-privileges` locally. In Azure: read-only rootfs where allowed (A-013); capability drop and `no-new-privileges` depend on what Container Apps enforces (A-021), recorded in verification.md by T006 and stated in `docs/02` | hadolint, Trivy config on Dockerfile, T025's `docker run` test with the three flags |
| Conversation isolation | memory keyed by principal + conversation id (D-014); `ENV=azure` on the container app | unit test: a second principal with the same `conversation_id` sees no turns; app plan assertion and smoke checks on `ENV` (Runtime settings) |
| Ids stay out of git | subscription, tenant and app client ids only in GitHub secrets; plan JSON generated in the deploy job, never committed (R-10) | gitleaks; `.gitignore`; `tests/iac/` fixture uses all-zero ids |
| AuthN on API | built-in auth `Return401` | SC-006 step in deploy job |
| Prompt injection | app detectors + platform doc-attack filter, fail-closed on filter error | `tests/injection/` (SC-005) |
| PII out of logs | `pii.py` on every log/trace/memory write | unit tests with seeded PII |
| Scanner exceptions (D-021) | a HIGH or CRITICAL finding fails the job unless it has its own entry: `.trivyignore` (`<id> exp:YYYY-MM-DD`, with a `# reason:` line above it) for Trivy image and config findings; `osv-scanner.toml` next to `uv.lock` (`[[IgnoredVulns]]` with `id`, `effectiveUntil`, `reason`) for OSV-Scanner. Expiry at most 90 days ahead. Findings without a fix are not skipped as a class (`ignore-unfixed` stays `false`). hadolint: inline `# hadolint ignore=<rule> # <reason>` only, no `.hadolint.yaml` ignore list. gitleaks: no exception file. A deliberate setting that a scanner flags (public ingress, D-003; public network on the OpenAI account) gets an entry whose reason names the decision. Both files exist from T004 with a header and no entries | `check_workflows.sh` fails on an entry without a reason or an expiry, an expiry more than 90 days ahead, `ignore-unfixed: true` in a workflow, or an `ignored:` list in `.hadolint.yaml`; an expired entry stops applying, so the scanner fails again (R-19); T040 reviews every entry |
| Fail-closed gates | every scanner `exit-code: 1`, no `continue-on-error`, scan jobs hold no Azure credentials; the deployed digest is scanned before the app apply; both Terraform plans are asserted before their apply; the ruleset on `main` requires the check contexts `ci-gate` and `gitleaks` (D-018) | `scripts/check_workflows.sh` in `lint` (pins, no `continue-on-error`, `ci-gate` needs every job); `scripts/check_ci.sh` (SC-007); T041 dry run; T030 |
| Supply chain | all actions by SHA (R-11), gitleaks and the `make scan` images by digest, Python base and uv images by tag in PR builds and by digest in the deploy build (`PYTHON_IMAGE` and `UV_IMAGE` build args, R-06), `uv.lock`, two `.terraform.lock.hcl` | Trivy, OSV-Scanner, `uv sync --locked`, `terraform init -lockfile=readonly`; `check_workflows.sh` fails on a `docker run` image in the `Makefile` without `@sha256:` |
| Trivy compromise lessons | SHA-pinned action; every Trivy step (`ci.yml` `image` and `iac`, `deploy.yml` `scan`) sets the Trivy version recorded in verification.md, never `latest`; scan jobs hold no credentials | R-12; `check_workflows.sh` fails on a trivy-action step without a `version:` input or with `latest` |

## CI/CD <!-- Source: spec.md#FR-014, spec.md#SC-007, spec.md#SC-011, spec.md#SC-012, spec.md#US5 -->

- **`ci.yml`** (every PR and push to `main`, `permissions: contents: read`, no Azure credentials): `lint` (ruff,
  mypy, `scripts/check_workflows.sh`), `test` (pytest incl. the injection suite and the stub domain check, stub
  provider), `smoke-eval` (`hrbot eval --mode rag --limit 10` on stub; `check_eval.py --schema-only --min-hit`
  from `eval/baselines.json` and `--max-refused 0`), `deps` (OSV-Scanner on `uv.lock`), `image` (hadolint, build with a stub index, Trivy
  image scan), `iac` (for each of `infra/platform` and `infra/app`: `terraform fmt -check`,
  `init -backend=false -lockfile=readonly`, `validate`; Trivy config on `infra/`; `pytest tests/iac` on the
  fixtures), `doccheck` (`scripts/doccheck.py`, SC-011). Jobs are added by the task that creates what they check,
  so CI is never red for a missing directory. None uses `continue-on-error`.
  The last job is **`ci-gate`** (D-018): `needs` every other job in the file, `if: always()`, and one step that
  fails unless every `needs.*.result` is `success`. `always()` is required because a job whose dependency
  failed is skipped, and a skipped check counts as successful for a required check (R-11). A job added later is
  added to `ci-gate`'s `needs` in the same task; `check_workflows.sh` fails if a job in `ci.yml` is missing from
  that list. No job sets `name:`, so the check context is the job id (A-028).
- **`deploy.yml`** (push to `main` and `workflow_dispatch`, so `make deploy` can start a run; D-012, D-013,
  D-018). `concurrency: {group: deploy-azure-prod, cancel-in-progress: false}`: a running deploy is never
  cancelled and two applies never run against one state. Four jobs, each `needs` the one before:
  1. `platform` (environment `azure-prod`, `id-token: write`): `azure/login` → `terraform plan -out` in
     `infra/platform` → `terraform show -json` → `pytest tests/iac --root platform --plan-json plan.json` →
     `terraform apply` of that plan → job output `openai_endpoint` from `terraform output -raw openai_endpoint`
     (the full v1 base URL, not a secret).
  2. `image` (environment `azure-prod`, `id-token: write`, `packages: write`): `azure/login` →
     `hrbot ingest` with `PROVIDER=azure` and `AZURE_OPENAI_ENDPOINT` = `needs.platform.outputs.openai_endpoint`,
     retried for up to 10 minutes while the role assignment propagates → resolve the Python and uv image
     digests → build → push to GHCR → output the image digest.
  3. `scan` (`contents: read`, `packages: read`, **no** Azure login): hadolint, OSV-Scanner on `uv.lock`, Trivy
     image scan of `ghcr.io/cjsy2001/llm-landing-lab@<digest>` at the pinned Trivy version, `exit-code: 1`, with
     the committed exception files.
  4. `app` (environment `azure-prod`, `id-token: write`): `azure/login` → `terraform plan -out` in `infra/app`
     with the digest → `terraform show -json` → `pytest tests/iac --root app --plan-json plan.json` →
     `terraform apply` of that plan → `scripts/smoke.sh` (healthz 200 with `"env":"azure","provider":"azure"`;
     unauthenticated `/v1/ask` → 401, SC-006; authenticated canonical question → 200 with ≥ 1 citation, A-019;
     authenticated `/openapi.json` → 404; every resource in the RG carries the five tags, SC-008; every role
     assignment of `id-llmlab-app` and `id-llmlab-deploy` has a scope inside the RG).
  After each `terraform apply`, in `platform` and in `app`, `scripts/tag_generated.sh` tags the generated alert
  rule (R-20). The GHCR package needed no owner step: it was public after the first `image` job. Only if `app`
  cannot pull the image does the owner make the package public on the package's own settings page and re-run
  `app` (A-022, R-20). Both plan and both assert steps get the fallback list from `infra/fallbacks.txt`
  (§ Azure resources "Fallback switch").

  **Plan assertions (`tests/iac/test_plan.py --root platform|app --plan-json <file> [--fallback a014|a018]…`,
  M13).** Each root has a list of resource types it must contain; a plan without one of them fails, so an
  assertion never passes on an empty set. `--fallback` changes the lists as the "Fallback switch" table says.
  | Root | Must contain | Asserted |
  |---|---|---|
  | `platform` | OpenAI account, 2 deployments, RAI policy, Log Analytics, App Insights, Container Apps env, `id-llmlab-app` (not with `--fallback a014` or `a018`), ≥ 2 role assignments (exactly 0 with `--fallback a018`) | output `openai_endpoint` matches `^https://oai-llmlab-[0-9a-f]{6}\.openai\.azure\.com/openai/v1/$`; `local_auth_enabled = false`; both deployments `NoAutoUpgrade`; workspace `daily_quota_gb = 0.1`; every role assignment uses `role_definition_name = "Cognitive Services OpenAI User"` and its scope is the OpenAI account (a known id inside the RG, or, when unknown at plan time, a configuration reference to the account resource); the five tags on every taggable resource |
  | `app` | container app, auth config | container env has `ENV=azure` and `PROVIDER=azure`; image reference contains `@sha256:`; min 0 / max 1 replicas; auth config `Return401`; the five tags on the container app |
- **`stages.yml`** (manual + on tag push `stage-*`): matrix over `stage-1..3`, checkout tag, `make test` and the
  SC-001 local smoke (SC-012).
- **`secrets.yml`**: existing job `gitleaks` (runs on every PR and push to `main`), action re-pinned by SHA,
  image pinned by digest.
- **Protection** (`scripts/protect.sh [--dry-run]`, owner's `gh` token, R-11): a ruleset on `main` with a
  `pull_request` rule (0 required approvals, because the owner is the only maintainer) and a
  `required_status_checks` rule with exactly two contexts, `ci-gate` and `gitleaks`; environment `azure-prod`
  limited to `main`. The owner runs it **once**, in T030, before merging the stage 2 PR: both contexts already
  report on that PR, and because `ci-gate` covers jobs added later the script never has to be run again.
  Stage 1 merges before the ruleset exists.

**Merge points (D-016).** One PR per stage. The owner reviews and merges; implementation pauses there.
**Fixes after a red deploy (L48).** The first deploy can only run after the stage 2 merge, when the ruleset is
already on. A red `platform`, `image`, `scan` or `app` job is fixed through a `fix/<slug>` PR into `main` with
the same two required checks; its merge starts the next deploy. T030 and T043 stay open until their deploy is
green. These PRs are not merge points and carry no tag.

| PR | Contains | After the merge |
|---|---|---|
| stage 1 | Phases 1 to 4 | tag `stage-1` |
| stage 2 | Phases 5 to 7 up to `deploy.yml`; `protect.sh` is run just before the merge | first deploy, teardown rehearsal, second deploy, Azure eval (T030, T043, T044) |
| stage 2 results | `eval/reports/latest-rag.*` and `latest-domain.json`, the numbers in `docs/02` and `docs/01`, tuned Azure thresholds | tag `stage-2` |
| stage 3 | Phases 8 to 10 (the agentic eval runs locally before the merge) | tag `stage-3`, run `stages.yml` |

## Test strategy <!-- Source: spec.md#SC-001..SC-012 -->

| SC | Test / command |
|---|---|
| SC-001 | `tests/integration/test_local_smoke.py`: start app (stub), POST the parental-leave question, assert 200 and ≥ 1 citation; also `make smoke-local` (`scripts/smoke_local.sh`: stub ingest, start the app on a free port, wait for `/healthz`, POST the question, require ≥ 1 citation, stop the app) |
| SC-002 | `tests/integration/test_ingest_idempotent.py`: ingest twice, assert chunk count unchanged and second run reports 0 added |
| SC-003 | `make eval MODE=rag PROVIDER=azure` → `retrieval_hit_rate` on `single` subset ≥ 0.80 and no refused test case (`scripts/check_eval.py --subset single --min-hit 0.80 --max-refused 0`), checked in T044 and again in T034 |
| FR-010 (domain) | `make domain-check` on the stub (T023, and in the `test` job) and `make domain-check PROVIDER=azure` (T044), each followed by `scripts/check_eval.py --domain … --max-on-topic-refused 0 --max-off-topic-answered 0 --min-off-topic-refused 0.5` |
| SC-004 | `make eval MODE=agentic PROVIDER=azure` → multi subset `correctness` > rag's, both in the report |
| SC-005 | `tests/injection/` (questions + `_planted/` docs, ingested into a temporary index) 100 % pass in CI; `tests/integration/test_ingest_idempotent.py` asserts that a default ingest holds no `_planted/` document |
| SC-006 | deploy job: `curl -s -o /dev/null -w '%{http_code}'` without token = 401 |
| SC-007 | `scripts/check_ci.sh`: the latest `ci.yml` and `secrets.yml` runs on `main` concluded `success` and no job has conclusion `skipped` (run in T030 and T035) |
| SC-008 | `scripts/smoke.sh`: `az resource list -g rg-stf-llm-landing-lab` and assert the five tags on each |
| SC-009 | teardown rehearsal (T043, D-017): `make teardown` then `az group exists -n rg-stf-llm-landing-lab` = `false` and no `oai-llmlab-` account in `az cognitiveservices account list-deleted`; the deploy that follows is green |
| SC-010 | this plan's Cost section exists before the first deploy task |
| SC-011 | `scripts/doccheck.py` runs `docs/doctest.yaml` commands and checks relative links |
| SC-012 | `stages.yml` matrix green |
| NFR-007 | `scripts/check_eval.py --max-p95-ms 8000` (rag) and `25000` (agentic) on the Azure reports (T044, T034); in-process latency, see § Evaluation |
| NFR-006 | `tests/unit/test_otel.py`: spans exported to an in-memory exporter carry the trace steps (T042); after the first deploy, `az monitor app-insights query --app appi-llmlab -g rg-stf-llm-landing-lab --analytics-query "requests \| where timestamp > ago(30m) \| count"` returns a count ≥ 1 (T030, A-030) |

Unit tests cover chunking, hashing, store upsert/delete, retrieval threshold, citation resolution, memory
bounds/TTL, the 401 for a missing principal with `ENV=azure`, the 422 for `mode=agentic` before stage 3, agent
step cap, tool identity binding, guardrail rules, the domain rule (keyword only, similarity only, both, neither),
PII redaction, content-filter mapping
(including `content_filter_error` → refusal), report schema.

## Phases <!-- Source: spec.md#US1..US7, D-004 -->

| Phase | Delivers | Tag |
|---|---|---|
| 1 Setup | Terraform 1.17 local install, uv project, Makefile (incl. `doctor` and `shellcheck`), `.env.example`, `.gitignore`, CI skeleton with pinned actions, the pin and exception checks and `ci-gate`, re-verification of prices/assumptions into verification.md | — |
| 2 Foundational | config, provider interface + stub, `VectorStore`, synthetic corpus + mock HR data + eval set | — |
| 3 US2 Ingest | `hrbot ingest`, idempotency | — |
| 4 US1 Basic RAG | retrieval, answer, citations, IDK, memory, trace model, principal, API, `make run`, `docs/00`, `docs/01` | `stage-1` |
| 5 US4 Eval | eval harness, reports, judge, stub baseline, smoke eval in CI | — |
| 6 US6 Guardrails | keyword list and domain set, injection/domain/PII, stub domain check, Azure provider with filter mapping | — |
| 7 US5 Azure | OTel export, Dockerfile, two Terraform roots, bootstrap/teardown, protection, deploy workflow, smoke, teardown rehearsal, Azure eval and domain check, `docs/02`, the rag numbers in `docs/01` | `stage-2` |
| 8 US3 Agentic | agent loop, tools, traces, agentic eval, `docs/03` | — |
| 9 US7 Lab | `gen_results.py`, `docs/04`, doccheck, `stages.yml` | — |
| 10 Polish | README, final review, stage 3 PR | `stage-3` |

Stage 2 bundles US4–US6 and US5 because "production hardening" is one chapter (D-004). Eval (Phase 5) comes
before guardrails so their effect is measured. Phases 9 and 10 ship in the stage 3 PR; `stage-3` is tagged on
that merge, so the tag also carries the lab chapters.

**Owner steps.** A task whose plan line starts with `owner:` in tasks.md needs the owner: `sudo` (T001),
`az login` to read the subscription's model quota (T006), `az login`, bootstrap, GitHub secrets and `protect.sh`
(T030; the GHCR visibility change planned there was not needed, R-20), teardown and the
second bootstrap (T043), the Azure evals (T044, T034),
merges and tag pushes (T018, T031, T035). T041 writes `protect.sh` and needs no owner step.

**Task tests are local.** A task's tests can be run when the task is worked. Proof that only a later event can
give (the first deploy, a tag push) belongs to the task where that event happens (T030, T035).

## Coverage check

| FR | Plan section |
|---|---|
| FR-001, FR-002 | Ingest; Vector index (R-03) |
| FR-003 | RAG; contracts/api.md |
| FR-004 | RAG (IDK path) |
| FR-005 | Conversation memory |
| FR-006, FR-007 | Agent loop |
| FR-008 | Telemetry |
| FR-009 | Evaluation |
| FR-010 | Guardrails |
| FR-011 | Azure resources (auth config); R-05 |
| FR-012 | Repository layout (`data/`) |
| FR-013 | Azure resources (two roots); R-10 |
| FR-014 | CI/CD (incl. deploy gate and protection) |
| FR-015 | Makefile; Teardown |
| FR-016 | Provider interface; R-01, R-02 |
| FR-017, FR-018 | Phases (tags); `docs/`. FR-017's "that stage's eval numbers": `docs/01` gets the rag numbers in T044, labelled as measured with the stage 2 code, because the eval harness does not exist at `stage-1` (L50) |
| FR-019 | Evaluation (`gen_results.py`) |

No entity beyond spec.md § Key Entities is introduced except `Trace.steps[]` items (`TraceStep`) and `Refusal`,
which are parts of Trace and the API response, defined in data-model.md.

## Analysis follow-up <!-- Source: analysis/cross-artifact-analysis-2026-12-04.md -->

Where each finding of the 2026-12-04 analysis is answered. High and Medium findings are also listed in
research.md R-17.

| Finding | Answer |
|---|---|
| H1 | § CI/CD `deploy.yml` jobs 1, 2, 4; § Azure resources "By" column; D-012 |
| H2 | § CI/CD `deploy.yml` job 3 and Protection; D-013 |
| M1 | § Evaluation (owner runs the Azure eval); § Azure resources role assignments |
| M2 | § Test strategy NFR-006; task T042 |
| M3 | § Azure resources (Entra app, Auth config); R-05 |
| M4 | § Evaluation (`latest-<mode>`, committed reports); `.gitignore` row |
| M5 | § Conversation memory; § RAG; D-014 |
| M6 | § Azure resources intro (tags, `owner`; five tags since D-026); A-023 |
| M7 | § Security controls, container row; A-021 |
| M8 | § Security controls "Ids stay out of git"; `deploy.yml` job 4 |
| M9 | § CI/CD note on the GHCR package (a remedy since D-026); A-022 |
| M10 | § Test strategy SC-007, SC-009, NFR-007; D-015 (since superseded by D-017) |
| M11 | § CI/CD "jobs are added by the task that creates what they check" |
| L1 | § Ingest and data-model.md use one chunk-id formula with the ordinal |
| L2 | § Repository layout lists every script, `tests/iac/`, the planner prompt, the Makefile targets and `make scan` |
| L3 | `scripts/check_workflows.sh` |
| L4 | tasks.md: T005 keeps `[P]`, T006 does not and runs after it; T006's test covers only its own assumptions |
| L5 | chunk size in characters, capacities as variables, threshold tuned on `dev` cases, stub baseline in `eval/baselines.json`, Trivy version read in T005 |
| L6 | SC-007 check covers `ci.yml` and `secrets.yml` |
| L7 | R-16 total aligned; § Phases has 10 phases; trace model listed in Phase 4. `spec.md` still says `status: draft` in its header: left as is, because the spec's recorded hashes must not change in a plan revision |
| L8 | § Provider interface (stub judge) |
| L9 | `api/principal.py`; task T016 |
| L10 | § Phases "Owner steps"; § CI/CD "Merge points"; D-016 |
| L11 | gitleaks by digest; `PYTHON_IMAGE` build arg |
| L12 | the client snippet lives in R-02 only; the pin rule lives in R-11 and is enforced by `check_workflows.sh` |

## Analysis follow-up 2 <!-- Source: analysis/cross-artifact-analysis-2026-12-04-2.md -->

Where each finding of the second analysis is answered. Details and sources are in research.md R-18.

| Finding | Answer |
|---|---|
| H3 | § Azure resources "Teardown" (force-delete, purge, checks); § Test strategy SC-009; D-017; A-025..A-027 |
| M12 | D-019; header note; § Repository layout `verification.md`; tasks T005, T006, T011, T041 write there |
| M13 | § CI/CD `deploy.yml` job 1 and "Plan assertions"; § Security controls rows 1 and 2 |
| M14 | § CI/CD `ci-gate` and Protection (one run, in T030); A-028; D-018 |
| M15 | § Azure resources "Runtime settings"; `deploy.yml` job 1 output and job 4 smoke; contracts/api.md `/healthz` |
| L13 | § Azure resources Bootstrap: tags on the group, storage account and identity only |
| L14 | Storage Blob Data Contributor on the `tfstate` container (table row; R-15; D-018) |
| L15 | § Azure resources "Fallback switch" (was "A-018 fallback") |
| L16 | § Phases "Task tests are local" |
| L17 | § Phases "Owner steps" (T006 added; T041 has none) |
| L18 | `make deploy`, `workflow_dispatch`, `concurrency` in § CI/CD |
| L19 | `scripts/smoke_local.sh`; § Test strategy SC-001 |
| L20 | one index file per provider (§ Provider interface, § Ingest, data-model.md) |
| L21 | § RAG: Azure threshold `0.0` until T044 |
| L22 | § Evaluation "Re-runs" |
| L23 | § Test strategy NFR-006 (App Insights query in T030) |
| L24 | role-scope checks name the two identities (§ Security controls, `deploy.yml` job 4) |
| L25 | `role_definition_name`; public ids are listed in `infra/public-ids.txt` with their doc URL and excluded from the GUID check (R-18) |
| L26 | `UV_IMAGE` build arg by digest; `make scan` images by digest (§ Security controls "Supply chain") |
| L27 | Runtime settings: the connection string is not a secret (A-029, with a fallback) |
| L28 | README gets the teardown and idle-cost lines in T027, before the first deploy |
| L29 | `--alert-email` (§ Azure resources Budget and Bootstrap) |
| L30 | `docs/01` names the results chapter without a link until `docs/04` exists |
| L31 | § Evaluation "What the latency is" and "Sampling"; A-031 |
| L32 | T004's digest check loops over the three files |

## Analysis follow-up 3 <!-- Source: analysis/cross-artifact-analysis-2026-12-06.md -->

Where each finding of the third analysis is answered. Sources are in research.md R-19.

| Finding | Answer |
|---|---|
| M16 | § Ingest "Skipped directories"; § Test strategy SC-005; tasks T011, T012 |
| M17 | § Guardrails `domain.py` (rule, domain set, tuning, check); "Other settings" `DOMAIN_THRESHOLD`; § Test strategy FR-010 (domain); D-020; tasks T045, T022, T023, T044 |
| L33 | § Repository layout `verification.md` row (T043 is a writer; status stays `verified`, evidence in the Note column); D-022 |
| L34 | task T003: one `git check-ignore -q` per path |
| L35 | tasks T005, T006: frozen files compared by sha256 with the plane's record; T036: generate twice and compare |
| L36 | § Azure resources "Teardown": five steps, what `--dry-run` prints; task T027 |
| L37 | § Azure resources "Fallback switch"; § CI/CD "Plan assertions" `--fallback`; tasks T027, T028, T029, T030 |
| L38 | "Fallback switch" row `a014`: bootstrap creates the registry and both role assignments |
| L39 | "Runtime settings": `openai_endpoint` is the full v1 base URL; asserted in the platform plan |
| L40 | § Agent loop "No principal in Azure"; contracts/api.md 401; tasks T013, T016 |
| L41 | § RAG: stub threshold starts at `0.10`, anchor tests, T014 adjusts, T020 tunes |
| L42 | § Azure resources "Other settings" |
| L43 | § Agent loop: 422 until T033; contracts/api.md; tasks T013, T033 |
| L44 | D-022 corrects D-012's teardown clause |
| L45 | § Security controls "Trivy compromise lessons"; tasks T004, T028, T029 |
| L46 | `make doctor`, `make shellcheck`, `yq` from a pinned container (§ Repository layout `Makefile`); task T003 |
| L47 | § Evaluation "Sampling": one `TEMPERATURE` setting; tasks T008, T014, T033 |
| L48 | § CI/CD "Fixes after a red deploy" |
| L49 | § Security controls "Scanner exceptions"; D-021; R-19; tasks T004, T025, T026, T028, T029, T040 |
| L50 | § Coverage check FR-017; task T044 |
| Not scored | A-032 (service principal), A-033 (budget recipients), A-034 (account delete with deployments): research.md, verified in T006 |
