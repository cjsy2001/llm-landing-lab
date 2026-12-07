# LLM Landing Lab

> seq: 001 · llm-landing-lab · status: draft · 2026-11-08

## Overview

**Problem.** Most LLM demos stop at a notebook: one prompt, one vector search, no tests, no auth, no cost
control, no teardown. The gap between "it answered once" and "it runs in production" is where the real
engineering lives, and it is rarely shown end to end.

**What this is.** A hands-on, staged path from demo to production for one LLM application: an **HR
assistant** that answers employee questions (leave, benefits, onboarding, policy) from a corpus of HR
documents. The app is built on a **perceive → reason → remember → act** architecture:

| Stage | Responsibility in this app |
|---|---|
| Perceive | Ingest the question and the HR corpus: parse, chunk, embed, index |
| Reason | Plan retrieval, call the LLM, ground the answer in cited sources |
| Remember | Short-term conversation memory and the long-term document index |
| Act | Return a cited answer, or call a tool (e.g. look up a leave balance in a mock HR system) |

The app grows in three increments, each independently runnable and evaluated:

1. **Basic RAG**: single-shot retrieve-then-generate with citations.
2. **Production hardening**: auth, guardrails, evaluation, observability, CI/CD, IaC on Azure.
3. **Agentic RAG**: an agent loop that decomposes questions and performs multi-hop retrieval and tool calls.

**Reader experience (D-004).** The reader gets a repo they run and read: runnable code plus tutorial chapters,
with one git tag per increment so each stage can be checked out and run on its own.

```
docs/
  00-architecture.md   perceive / reason / remember / act
  01-basic-rag.md      run it, ask, see citations          (tag stage-1)
  02-hardening.md      auth, guardrails, CI, Azure          (tag stage-2)
  03-agentic.md        multi-hop, tools, traces             (tag stage-3)
  04-results.md        eval comparison, generated from reports
```

Each stage chapter follows the same shape: the problem the previous stage had → the change → commands to run →
expected output → that stage's eval numbers.

**Who it's for.** The repo owner (as a portfolio piece) and readers who want a reproducible reference for
taking an LLM app to production on Azure with security gates on.

**"Portfolio-ready" here means:** a reader can clone the repo, run the app locally against a synthetic corpus
in one command, see evaluation numbers that compare the three increments, deploy it to Azure from CI via OIDC
with every security gate green, and tear it all down with one documented command.

## User Scenarios

- **US1: Ask a grounded question (basic RAG).**
  Given the synthetic HR corpus is indexed, when an employee asks "How many days of parental leave do I get?",
  then the assistant answers using only retrieved passages and cites at least one source document; when no
  relevant passage exists, it says it does not know instead of guessing.
- **US2: Ingest and re-index the corpus.**
  Given a folder of HR documents (Markdown/PDF), when the operator runs the ingest command, then the documents
  are chunked, embedded and indexed, and re-running on an unchanged corpus is idempotent (no duplicate chunks).
- **US3: Multi-hop question (Agentic RAG).**
  Given the indexed corpus and a mock HR system tool, when an employee asks a question that needs two facts
  from different documents or a tool call (e.g. "If I start parental leave next month, how much of my
  remaining vacation carries over?"), then the agent decomposes it, retrieves for each hop, optionally calls
  the tool, and returns one answer whose trace shows each hop and its citations.
- **US4: Measure quality.**
  Given a versioned evaluation set of question/expected-answer/expected-source triples, when the operator runs
  the eval command, then a report shows per-increment scores (retrieval hit rate, groundedness, answer
  correctness), so the increments can be compared.
- **US5: Deploy and tear down on Azure.**
  Given the repo on GitHub, when a change merges to `main`, then CI builds, scans, and deploys the app to Azure
  via OIDC with Terraform; and when the operator runs the documented teardown command, then the spec's
  resource group and everything in it is deleted.
- **US6: Resist misuse.**
  Given the deployed assistant, when a user attempts prompt injection (in the question or planted in a corpus
  document), asks out-of-scope questions, or calls the API without authentication, then the request is refused
  or contained, and the event is logged without logging secrets or personal data.
- **US7: Follow the lab.**
  Given a fresh clone, when the reader checks out tag `stage-N` and follows `docs/0N-*.md`, then every command
  in the chapter runs and produces the output the chapter shows.

## Functional Requirements

- **FR-001** The system MUST provide an ingest command that parses Markdown and PDF documents, chunks them,
  embeds the chunks and writes them to a vector index.
- **FR-002** Ingest MUST be idempotent: re-ingesting an unchanged document MUST NOT create duplicate chunks
  (content-hash keyed).
- **FR-003** The system MUST expose an HTTP API endpoint that accepts a question (plus an optional
  conversation id) and returns an answer with a list of citations (document id, chunk id, snippet).
- **FR-004** In basic RAG mode, the answer MUST be generated only from retrieved passages, and the system MUST
  return an explicit "I don't know" style response when retrieval yields no passage above a relevance threshold.
- **FR-005** The system MUST keep short-term conversation memory per conversation id, bounded by a
  configurable number of turns.
- **FR-006** In agentic mode, the system MUST run an agent loop that can decompose a question into sub-queries,
  retrieve per sub-query (multi-hop), and call registered tools, bounded by a configurable max number of steps.
- **FR-007** The system MUST include at least one tool backed by a mock HR system (e.g. leave balance lookup)
  with synthetic data only.
- **FR-008** The API MUST return a per-request trace (steps, retrieved chunk ids, tool calls, token usage) when
  a debug flag is set, and MUST emit the same as structured telemetry.
- **FR-009** The system MUST provide an eval command that runs a versioned eval set against a chosen mode
  (`rag` | `agentic`) and writes a machine-readable report (JSON) plus a Markdown summary.
- **FR-010** The system MUST apply input and output guardrails: detect prompt-injection patterns in the
  question and in retrieved passages, restrict answers to the HR domain, and redact PII patterns from logs.
- **FR-011** The deployed API MUST require authentication (Microsoft Entra ID token); unauthenticated requests
  MUST receive 401.
- **FR-012** The repo MUST ship a synthetic HR corpus and synthetic mock-HR data; no real employee or company
  data is ever committed.
- **FR-013** Infrastructure MUST be defined in Terraform (≥ 1.6) with remote state in Azure Storage, in a
  per-spec resource group `rg-stf-llm-landing-lab`, with every resource tagged `project`, `spec`, `owner`.
- **FR-014** CI MUST, on every PR: lint, run unit tests, run gitleaks, scan dependencies and the container
  image, validate Terraform, and run a small smoke eval; on merge to `main` it MUST deploy via GitHub OIDC.
- **FR-015** The repo MUST document a one-command local run (`make run` or equivalent) and a one-command
  teardown of the Azure environment.
- **FR-016** The LLM and embedding providers MUST be behind an interface so the app can run against a cloud
  model in Azure and a local/stub model in tests. The primary deployed provider is **Azure OpenAI** (chat and
  embeddings) via managed identity (D-001).
- **FR-017** The repo MUST contain the chapters `docs/00-architecture.md`, `docs/01-basic-rag.md`,
  `docs/02-hardening.md`, `docs/03-agentic.md` and `docs/04-results.md`. Each stage chapter MUST state the
  problem, the change, the run commands, the expected output and that stage's eval numbers.
- **FR-018** Each increment MUST be tagged (`stage-1`, `stage-2`, `stage-3`) and runnable from its tag.
- **FR-019** `docs/04-results.md` MUST be generated from the eval JSON reports by a script, not hand-typed.

## Non-Functional Requirements

- **NFR-001 Security (secrets).** No secrets in code, tests, docs, commits, the plane or memories. Runtime
  secrets come from Azure Key Vault or managed identity; CI uses OIDC only. gitleaks pre-commit and CI stay on.
- **NFR-002 Security (least privilege).** The container runs non-root, read-only rootfs where possible,
  dropped capabilities, `no-new-privileges`. Azure identities get resource-scoped roles; no Owner/Contributor
  at subscription scope.
- **NFR-003 Security (gates fail closed).** Every scanner that errors fails its job; no `continue-on-error`
  on security steps.
- **NFR-004 Supply chain.** GitHub Actions pinned to a major tag (SHA for third-party), base image pinned by
  tag (digest for release), Terraform provider lockfile committed, Python dependencies locked.
- **NFR-005 Cost.** Idle-month cost of the deployed environment is estimated in plan.md before deployment and
  targets ≤ USD 30/month idle (Assumption A-004); consumption/serverless tiers are preferred.
- **NFR-006 Operability.** Structured JSON logs and traces flow to Azure Monitor / Application Insights;
  a health endpoint reports dependency status.
- **NFR-007 Latency.** p95 end-to-end latency ≤ 8 s for basic RAG and ≤ 25 s for agentic mode on the eval set
  (Assumption A-005).
- **NFR-008 Reproducibility.** Eval runs record the model ids, prompt versions, corpus hash and eval-set
  version so a result can be reproduced.

## Success Criteria

- **SC-001** `make run` followed by a scripted `curl` to the local API returns HTTP 200 with ≥ 1 citation for
  the canonical parental-leave question.
- **SC-002** Running ingest twice on the same corpus leaves the index chunk count unchanged (asserted by a test).
- **SC-003** `make eval MODE=rag` produces `eval/reports/*.json` with retrieval hit rate ≥ 0.80 on the
  single-hop subset.
- **SC-004** `make eval MODE=agentic` scores higher answer correctness than `MODE=rag` on the multi-hop subset
  (both numbers in the report).
- **SC-005** The prompt-injection test suite (questions plus planted corpus documents) passes 100% in CI.
- **SC-006** An unauthenticated request to the deployed API returns 401 (scripted check in the deploy job).
- **SC-007** On `main`, the CI workflow is green with gitleaks, dependency scan, image scan and
  `terraform validate` steps all executed (none skipped).
- **SC-008** `az resource list -g rg-stf-llm-landing-lab` shows every resource carrying the `project`, `spec`
  and `owner` tags.
- **SC-009** The documented teardown command leaves `az group exists -n rg-stf-llm-landing-lab` returning
  `false`.
- **SC-010** `plan.md` contains an idle-month cost table before the first deploy task runs.
- **SC-011** A CI doc-check job runs every chapter's commands listed in its doc-test manifest and fails if any
  command fails or any relative link in `docs/` is broken.
- **SC-012** `git tag -l 'stage-*'` lists 3 tags, and a CI job checks out each tag and passes `make test` plus
  the local smoke request from SC-001.

## Key Entities

- **Document**: id, source path, content hash, title, type (md/pdf), ingested_at.
- **Chunk**: id, document id, ordinal, text, embedding vector, content hash.
- **Conversation**: id, turns (bounded), created_at; no PII retained beyond the configured window.
- **Trace**: request id, mode, steps (sub-query, retrieved chunk ids, tool call, tokens), latency.
- **EvalCase**: id, question, expected answer, expected source document ids, hop count (1 or 2+).
- **EvalReport**: run id, mode, model ids, prompt version, corpus hash, metrics, per-case results.
- **MockEmployee** (synthetic): id, leave balances, start date; used only by the mock HR tool.

## Out of Scope

- Real HR data, real employee records, or integration with a real HRIS.
- A rich chat UI beyond a minimal demo page or CLI client.
- Fine-tuning or training models.
- Multi-tenant isolation and per-user document ACLs (documented as a future step).
- High availability / multi-region deployment.
- A published docs site (e.g. GitHub Pages) and a public anonymous demo (possible later steps; D-004).

## Assumptions

- **A-001** Implementation language is Python 3.12 with FastAPI for the API (common LLM ecosystem, good test tooling).
- **A-002** The app is containerised and deployed to Azure Container Apps (consumption), per the azure rules' cost preference.
- **A-003** The vector index is an embedded/local store for dev and a managed or low-cost store in Azure; the exact choice is a plan-phase decision recorded in research.md.
- **A-004** Idle-month cost target ≤ USD 30, excluding per-token model usage.
- **A-005** Latency targets in NFR-007 are initial guesses, to be revisited after the first eval run.
- **A-006** The synthetic HR corpus is authored for this repo (≈ 20–40 short policy documents) and an eval set of ≈ 50 cases (≈ 30 single-hop, ≈ 20 multi-hop).
- **A-007** Agent orchestration is hand-rolled or uses a thin library; the choice is a plan-phase decision.
- **A-008** Evaluation uses a mix of deterministic metrics (retrieval hit rate) and an LLM-as-judge for groundedness/correctness, with the judge prompt versioned.

## Open Questions

- **Q-001** Primary LLM provider. **Resolved:** Azure OpenAI (D-001).
- **Q-002** Azure region, subscription and naming prefix. **Resolved:** eastus2, default az CLI subscription, prefix `llmlab` (D-002).
- **Q-003** Public or private exposure. **Resolved:** public ingress with Entra ID auth (D-003).

## Clarifications

### Session 2026-11-08

- Q: Which LLM provider is primary for the deployed app? → A: Azure OpenAI for chat and embeddings, via managed identity; a stub in tests (source: user) → D-001
- Q: Which Azure region? → A: `eastus2` (source: user) → D-002
- Q: Which naming prefix and subscription? → A: prefix `llmlab` (e.g. `ca-llmlab-api`); the owner's default az CLI subscription, with the ID never committed and CI reading it from a GitHub secret (source: user) → D-002
- Q: How is the deployed API exposed? → A: public Container Apps ingress with Microsoft Entra ID auth, scaling to zero (source: user) → D-003
- Q: What does a reader experience? → A: repo + tutorial chapters (`docs/00`–`04`), one git tag per stage, results chapter generated from eval reports (source: user) → D-004
