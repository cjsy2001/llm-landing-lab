# Research: LLM Landing Lab

> seq: 001 · llm-landing-lab · phase: plan · 2026-11-09 · revised 2026-12-04 after
> analysis/cross-artifact-analysis-2026-12-04.md (see R-17) and 2026-12-06 after
> analysis/cross-artifact-analysis-2026-12-04-2.md (see R-18) and 2026-12-07 after
> analysis/cross-artifact-analysis-2026-12-06.md (see R-19) and 2026-12-21 after the first Azure deployment
> (see R-20, D-026)
>
> This file is frozen once the plan phase is complete. Verification tasks record their results in
> [verification.md](verification.md) (R-18); where an older sentence below says a task "records it here", read
> "in verification.md".

Every fact below was read on **2026-11-09** from the cited page or API response. Anything not confirmed from a
source is listed under **Assumptions** at the end (A-009..) and has a Setup task that verifies it before it is
relied on. Prices are USD, pay-as-you-go, eastus2 unless noted. Several azure.microsoft.com pricing pages
rendered price placeholders, so prices marked † come from Microsoft's Retail Prices API
(`https://prices.azure.com/api/retail/prices`, filtered by `armRegionName eq 'eastus2'`); **re-query before the
first deploy** (task T005).

---

## R-01 Chat and embedding models <!-- Source: spec.md#FR-016 -->

**Decision.** Chat: **gpt-5.4-mini (2026-03-17)**, deployment type **GlobalStandard**. Embeddings:
**text-embedding-3-small (v1)**, GlobalStandard. Both called through the Azure OpenAI **v1 API**
(`https://<name>.openai.azure.com/openai/v1/`) with the plain `OpenAI` client and Chat Completions with tools.
`version_upgrade_option = "NoAutoUpgrade"` so eval numbers stay reproducible (NFR-008).

**Rationale.**
- eastus2 offers gpt-5.4-mini under GlobalStandard and DataZoneStandard (not regional Standard); GA, retires
  2027-09-21. text-embedding-3-small is GA in eastus2 under all three types, retires 2028-02-09.
  ([region availability](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability),
  [retirement schedule](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule))
- gpt-5.4-mini supports "functions, tools, and parallel tool calling" on Chat Completions
  ([models](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/models)).
- gpt-4o-mini and gpt-4.1-mini are **deprecated**: a subscription that has never deployed them cannot deploy
  them now ([model retirements](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirements)).
- GlobalStandard processes requests in any Azure region. The corpus and mock HR data are synthetic (FR-012), so
  data residency does not constrain this; DataZoneStandard (US) is the drop-in if it ever does.
- The v1 API needs no `api-version`, and the `OpenAI()` client refreshes Entra tokens itself
  ([API lifecycle](https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle)).

**Alternatives.** gpt-5.6-* (GA, retires 2028-01-11) is stronger, but Chat Completions plus function tools
require `reasoning_effort = none` and the docs steer tool calling to the Responses API
([models](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/models)); keeping one API surface for
RAG and agent mode matters more for a teaching repo. gpt-5-mini retires earlier (2027-07-13). gpt-4o-mini is not
deployable on a fresh subscription.

**Prices.** text-embedding-3-small $0.02 / 1M tokens (Global)
([retirements page price table](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/model-retirements)).
gpt-5.4-mini per-token price: **not yet read** (A-010, task T005). Token usage is excluded from the idle target
(A-004).

## R-02 Keyless auth to Azure OpenAI <!-- Source: spec.md#FR-016, spec.md#NFR-001, spec.md#NFR-002 -->

**Decision.** `azure-identity` `ManagedIdentityCredential(client_id=…)` (in Azure) / `DefaultAzureCredential`
(local `az login`) → `get_bearer_token_provider(cred, "https://ai.azure.com/.default")` → `OpenAI(base_url=…,
api_key=token_provider)`. The account has `local_auth_enabled = false` and a `custom_subdomain_name`. The app's
identity gets **Cognitive Services OpenAI User** scoped to the one account.

**Rationale.**
- The scope `https://ai.azure.com/.default` and the snippet are from
  [managed identity how-to](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/managed-identity);
  Entra auth needs a custom subdomain (same page).
- Cognitive Services OpenAI User can "make inference API calls with Microsoft Entra ID" and cannot read keys or
  change deployments; it can be assigned on a single resource; assignments take up to 5 minutes
  ([RBAC](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/role-based-access-control)).
- `disableLocalAuth` turns API keys off; propagation can take hours
  ([disable local auth](https://learn.microsoft.com/en-us/azure/ai-services/disable-local-auth)).
- Terraform `azurerm_cognitive_account`: `kind = "OpenAI"`, `local_auth_enabled` defaults to `true`,
  `custom_subdomain_name` forces replacement once set (azurerm 5.13.0 docs,
  [registry](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/cognitive_account)).

**Versions.** `openai` 3.46.0, `azure-identity` 1.27.0, both Python ≥ 3.10
([openai](https://pypi.org/project/openai/), [azure-identity](https://pypi.org/project/azure-identity/)).

## R-03 Vector index <!-- Source: spec.md#FR-001, spec.md#FR-002, spec.md#NFR-005 -->

**Decision.** An **embedded index**: one SQLite file per embedding provider (`data/index/hr-<provider>.sqlite`, Python stdlib `sqlite3`) holding
documents, chunks (primary key = content hash) and float32 embedding blobs; search is exact cosine similarity in
numpy over all chunks. Behind a `VectorStore` interface. The deploy job builds the index and bakes it into the
image (read-only at runtime).

**Rationale.**
- The corpus is 20–40 short documents (A-006), a few thousand chunks at most: exact search over that many
  vectors is trivially fast and gives deterministic results for the eval.
- No new dependency: `sqlite-vec` 0.1.9 says "pre-v1, so expect breaking changes!"
  ([sqlite-vec](https://github.com/asg017/sqlite-vec)); `lancedb` 0.41.0 is classified "Development Status :: 3 -
  Alpha" ([PyPI](https://pypi.org/project/lancedb/)).
- Idle cost $0 (it is a file in the image).

**Alternatives (idle-month cost).**

| Option | Idle / month | Why not |
|---|---|---|
| Azure AI Search Free | $0 | 50 MB, 3 indexes, one per subscription; "might be deleted after extended periods of inactivity"; no semantic ranker ([limits](https://learn.microsoft.com/en-us/azure/search/search-limits-quotas-capacity)) |
| Azure AI Search Basic | ≈ $73.73 † | breaks the $30 target (NFR-005) |
| Cosmos DB NoSQL serverless + vector | ≈ $0 (RU $0.25/1M †) | `quantizedFlat`/`diskANN` need ≥ 1,000 vectors or fall back to a full scan ([vector search](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/vector-search)); an extra service for no gain at this size |
| PostgreSQL Flexible B1ms + pgvector | ≈ $16.09 † | standing cost; auto-restarts 7 days after a stop ([stop server](https://learn.microsoft.com/en-us/azure/postgresql/configure-maintain/how-to-stop-server)) |
| chromadb 1.5.9 | $0 | heavy dependency tree for a few thousand vectors |

The `VectorStore` interface leaves AI Search as a documented next step if the corpus grows.

## R-04 Hosting: Container Apps consumption <!-- Source: spec.md#FR-003, spec.md#NFR-005 -->

**Decision.** One Container Apps **consumption-only** environment and one app, `minReplicas = 0`,
`maxReplicas = 1`, 0.5 vCPU / 1 GiB.

**Rationale.** "When a revision is scaled to zero replicas, no resource consumption charges are incurred"; the
monthly free grant is 180,000 vCPU-s, 360,000 GiB-s and 2M requests per subscription; the $0.10/h environment
meter applies to Dedicated profiles, private endpoints and planned maintenance only
([billing](https://learn.microsoft.com/en-us/azure/container-apps/billing)). Active prices: vCPU $0.000024/s,
memory $0.000003/GiB-s, requests $0.40/1M (same page). `maxReplicas = 1` keeps in-process conversation memory
consistent (FR-005) and caps spend.

## R-05 API authentication <!-- Source: spec.md#FR-011, spec.md#SC-006 -->

**Decision.** Container Apps **built-in authentication** with the Microsoft Entra ID provider and
`globalValidation.unauthenticatedClientAction = Return401`; callers present a bearer access token whose `aud`
is the API app registration. `/healthz` is excluded from auth for the platform probe. The app also reads the
validated principal from the `X-MS-CLIENT-PRINCIPAL` header injected by the auth sidecar (A-012).

**Rationale.** `Return401` is an allowed value of `unauthenticatedClientAction`
([authConfigs ARM schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.app/containerapps/authconfigs));
the docs recommend 401 for APIs ([Container Apps auth](https://learn.microsoft.com/en-us/azure/container-apps/authentication));
a token "presented … via the standard OAuth 2.0 Authorization header" is validated and its audience checked
([Entra provider](https://learn.microsoft.com/en-us/azure/app-service/configure-authentication-provider-aad)).
No separate charge is listed (cost treated as $0, A-011).

**Token flow (revised 2026-12-04, M3).** The API app registration uses the identifier URI `api://<app client
id>` (A-024), so the audience is that value, not a hand-picked name. The auth config sets the tenant-specific
issuer, `allowedAudiences = [api://<app client id>]` and `allowedApplications` = the two callers below. The app
client id reaches CI as the GitHub secret `API_APP_CLIENT_ID`; it is never committed.

| Caller | How it gets a token | Assumption |
|---|---|---|
| `scripts/smoke.sh` in the deploy job | `az account get-access-token --resource api://<app client id>` as `id-llmlab-deploy` | A-019 |
| Owner or reader (docs/02) | the same command after `az login`; bootstrap pre-authorizes the Azure CLI client for scope `ask` | A-020 |

**Alternatives.** Validating JWTs in FastAPI (more code to get wrong, duplicated by the platform); API
Management in front (standing cost).

## R-06 Container image and registry <!-- Source: spec.md#FR-014, spec.md#NFR-002, spec.md#NFR-004 -->

**Decision.** Multi-stage Dockerfile: builder `python:3.12.16-slim-trixie` with uv copied from
`ghcr.io/astral-sh/uv:0.13.7`, `uv sync --locked --no-dev --no-editable`; runtime `python:3.12.16-slim-trixie`,
UID 10001, no shell tools added, `readOnlyRootFilesystem` where the platform allows (A-013). The release image
is pushed to **GitHub Container Registry** (public, the repo is public) and deployed **by digest**.

**Rationale.**
- `python:3.12-slim` currently resolves to `3.12.16-slim-trixie` ([Docker Hub](https://hub.docker.com/_/python/tags?name=3.12)).
- uv's Docker guide documents `COPY --from=ghcr.io/astral-sh/uv:<ver> /uv /uvx /bin/`, `uv sync --locked`,
  `--no-editable` for multi-stage, `UV_COMPILE_BYTECODE=1`
  ([uv docker guide](https://github.com/astral-sh/uv/blob/main/docs/guides/integration/docker.md)).
- Container Apps "supports containers from any public or private container registry"
  ([containers](https://learn.microsoft.com/en-us/azure/container-apps/containers)). A credential-free GHCR pull is
  implied, not stated (A-014).
- ACR Basic is ≈ $5.07/month † and would need an AcrPull identity; GHCR costs $0.

**Revised 2026-12-04.**
- *Hardening (M7).* The security rule also asks for dropped capabilities and `no-new-privileges`. Locally the
  image is tested with `docker run --read-only --cap-drop ALL --security-opt no-new-privileges`. Whether
  Container Apps exposes or enforces these is not known (A-013, A-021); T006 records what the platform does in
  verification.md and `docs/02` states the residual.
- *Release digest (L11).* The Dockerfile takes `ARG PYTHON_IMAGE` (default: the tag above). The deploy job
  resolves the tag to a digest with `docker buildx imagetools inspect` and builds with
  `--build-arg PYTHON_IMAGE=python:3.12.16-slim-trixie@sha256:…`; the digest is written to an image label.
  The uv image is handled the same way with `ARG UV_IMAGE` (default `ghcr.io/astral-sh/uv:0.13.7`), resolved to
  a digest in the deploy job (revised 2026-12-06, L26).
- *Package visibility (M9).* A package pushed to GHCR for the first time is expected to be private (A-022).
  In this lab it was public without an owner step, so the step is a remedy only (revised 2026-12-21, R-20).

**Alternatives.** Distroless `gcr.io/distroless/python3-debian13`: its Python minor is not stated in the README
(likely not 3.12; [distroless](https://github.com/GoogleContainerTools/distroless)). Chainguard Python: free-tier
version pinning not confirmed ([Chainguard](https://edu.chainguard.dev/chainguard/chainguard-images/getting-started/python/)).

## R-07 Agent orchestration <!-- Source: spec.md#FR-006, spec.md#FR-007 -->

**Decision.** A **hand-rolled tool-calling loop** on the `openai` SDK (A-007 resolved): plan → per-sub-query
retrieve → optional tool call → synthesize, capped at `AGENT_MAX_STEPS` (default 6). Tools are registered with
a JSON schema and a Python callable.

**Rationale.** OpenAI documents tool calling as "a multi-step conversation between your application and a
model" with a full loop example ([function calling](https://developers.openai.com/api/docs/guides/function-calling)).
For a lab, the loop *is* the lesson; a framework would hide it.

**Alternatives.** LangGraph 1.2.20 (Production/Stable, [PyPI](https://pypi.org/project/langgraph/)); Microsoft
Agent Framework `agent-framework` 1.25.0, the stated successor to Semantic Kernel and AutoGen
([agent-framework](https://github.com/microsoft/agent-framework/releases),
[semantic-kernel README](https://github.com/microsoft/semantic-kernel),
[autogen README](https://github.com/microsoft/autogen)). Either is a reasonable "stage 4" chapter; neither is
needed to meet FR-006.

## R-08 Evaluation <!-- Source: spec.md#FR-009, spec.md#NFR-008, spec.md#SC-003, spec.md#SC-004 -->

**Decision.** An **in-repo eval harness**: retrieval hit rate (deterministic: any expected source id in the
top-k), groundedness and answer correctness by an **LLM judge** with a versioned prompt
(`src/hrbot/eval/prompts/judge_v1.md`), called through the same provider interface. Reports record model ids,
prompt versions, corpus hash and eval-set version.

**Rationale.** ragas 0.4.3 has had no release since 2026-01-13 and moved repos
([ragas releases](https://github.com/vibrantlabsai/ragas/releases)); its Azure judge path goes through LangChain
wrappers ([ragas evaluator docs](https://github.com/vibrantlabsai/ragas/blob/main/docs/extra/components/choose_evaluator_llm.md)).
`azure-ai-evaluation` 1.18.11 is maintained and has `GroundednessEvaluator` and `ToolCallAccuracyEvaluator`
([PyPI](https://pypi.org/project/azure-ai-evaluation/)), but pulls a large dependency set. A ~150-line judge keeps
the metric definitions visible in the chapter, and `azure-ai-evaluation` stays a documented cross-check.

## R-09 Guardrails and prompt injection <!-- Source: spec.md#FR-010, spec.md#US6, spec.md#SC-005 -->

**Decision.** Two layers, both fail-closed.
1. **Platform:** the Azure OpenAI deployment's content filter, with user-prompt attack detection (on by default)
   and **document attack detection enabled** through a custom content-filter (RAI) policy; retrieved passages
   are passed in the documented document-delimiter format.
2. **App (offline-testable):** a deterministic injection detector on the question and on every retrieved
   passage (passages that match are dropped and logged), an HR-domain classifier (refuse off-topic), PII
   redaction on all log/trace output.

The client maps HTTP 400 `code: content_filter` and `finish_reason: content_filter` to a refusal, and treats
`content_filter_results.error.code = content_filter_error` (**the filter was unavailable**) as a refusal too.

**Rationale.** Default policy: jailbreak (user prompt attack) on, indirect (document) attack off
([default safety policies](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/default-safety-policies));
indirect detection needs document delimiters and a per-deployment custom filter; a filtered prompt is HTTP 400
`content_filter`, a filtered completion has `finish_reason: "content_filter"`; when the filter system is
unavailable the request **completes unfiltered** with `content_filter_error`
([content filter](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/content-filter)). That last
behaviour is fail-open, so the app closes it (NFR-003 spirit). The app layer exists because CI runs offline
against the stub provider and SC-005 must be provable there.

**Alternatives.** A separate Azure AI Content Safety resource (F0: 5,000 text records/month, usage stops at the
limit, [pricing](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/content-safety/)):
duplicates what the deployment filter already does.

## R-10 Infrastructure as code <!-- Source: spec.md#FR-013, spec.md#US5 -->

**Decision.** Terraform **1.17.x** (local install via the HashiCorp apt repo), providers `hashicorp/azurerm`
**~> 5.13** and `Azure/azapi` (for resources azurerm does not model, A-015), lockfile committed. Backend
`azurerm` with `use_oidc = true` and `use_azuread_auth = true`; state in a blob container in a storage account
inside `rg-stf-llm-landing-lab`.

**Rationale.**
- Terraform v1.17.1 released 2026-10-28 ([releases](https://github.com/hashicorp/terraform/releases));
  azurerm 5.13.0 published 2026-11-05 ([registry](https://registry.terraform.io/providers/hashicorp/azurerm/latest)).
- Install on Ubuntu from `https://apt.releases.hashicorp.com` with the keyring at
  `/usr/share/keyrings/hashicorp-archive-keyring.gpg` ([install](https://developer.hashicorp.com/terraform/install)).
  The local 0.13.7 is far below the ≥ 1.6 rule.
- Backend: `use_oidc`, `use_azuread_auth`; role Storage Blob Data Contributor; "state locking and consistency
  checking with Azure Blob Storage native capabilities"
  ([azurerm backend](https://developer.hashicorp.com/terraform/language/backend/azurerm)); Microsoft: "Azure
  Storage blobs are automatically locked before any operation that writes state"
  ([store state](https://learn.microsoft.com/en-us/azure/developer/terraform/store-state-in-azure-storage)).
  Neither page names the lease mechanism (A-016).
- `azurerm_cognitive_deployment`: `sku.name` `GlobalStandard`, `capacity` in thousands of TPM,
  `version_upgrade_option`, `rai_policy_name`
  ([registry](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/cognitive_deployment)).

**State inside the spec RG.** Teardown ends with `az group delete` (SC-009), which also removes state;
bootstrap re-creates it. Before the group delete, teardown permanently deletes the Log Analytics workspace and
purges the OpenAI account so that their names are free again (revised 2026-12-06, H3; R-18, D-017). This keeps
"destroy the spec cleanly" literally true.

**Two root modules (revised 2026-12-04, H1, D-012).** `infra/platform` (state key `platform.tfstate`) holds
everything that must exist before the index can be built: the OpenAI account, both deployments, the content-filter
policy, Log Analytics, App Insights, the Container Apps environment, `id-llmlab-app` and the role assignments.
`infra/app` (state key `app.tfstate`) holds the container app and its auth config and takes the image digest as
a variable. `infra/app` finds the platform resources with data sources by name; names that need a unique
suffix use `substr(sha1(<resource group id>), 0, 6)`, so both roots compute the same value with no shared
state. This gives a real apply order (platform → image → app) without `-target`. Each root has its own committed
`.terraform.lock.hcl`.

**Plan JSON is never committed (M8).** `terraform show -json` output carries the subscription and tenant ids
(D-002). The IaC assertions run in the deploy job on a freshly generated plan; `*.tfplan` and `plan.json` are in
`.gitignore`. The assertion code itself is unit-tested against a small hand-written fixture with all-zero ids.

## R-11 CI/CD and OIDC <!-- Source: spec.md#FR-014, spec.md#NFR-001, spec.md#NFR-003, spec.md#NFR-004 -->

**Decision.** `azure/login@<sha> # v3.1.0` with `client-id`, `tenant-id`, `subscription-id` from GitHub
**secrets**, `permissions: id-token: write, contents: read`. The deploy job runs in GitHub environment
`azure-prod`; the federated credential subject is the immutable form
`repo:OWNER@<owner id>/REPO@<repo id>:environment:azure-prod` (revised 2026-12-21, R-20; the form without ids,
`repo:cjsy2001/llm-landing-lab:environment:azure-prod`, is refused for this repository).

**Rationale.** azure/login is on v3 (README uses `@v3`; latest v3.1.0) and needs those three inputs plus
`id-token: write` ([azure/login](https://github.com/Azure/login)). Federated credential: issuer
`https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange`, subject formats for branch,
environment and pull request; no wildcards ([workload identity federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-create-trust)).
An environment subject (not a branch) lets the environment's protection rules gate deploys.

**Pins** (tag → full SHA, read from each repo's tags on 2026-11-09):

| Action | Tag | SHA |
|---|---|---|
| actions/checkout | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| actions/setup-python | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| astral-sh/setup-uv | v10.3.3 | `68559e99cc807c1eb7e9238fd43a15bba460eec2` |
| docker/setup-buildx-action | v4.4.1 | `f87e5991a6d7451dcb8d9637bfbc97413f497069` |
| docker/login-action | v4.8.0 | `8aa5831fb8d48d8f76594c7ddde61ae58019f550` |
| docker/build-push-action | v7.4.0 | `c3c9e263c25d99ce0380d002d59b67737d91b0dc` |
| hashicorp/setup-terraform | v4.0.1 | `dfe3c3f87815947d99a8997f908cb6525fc44e9e` |
| azure/login | v3.1.0 | `a641126d1b8aa4d1fa005f4f92df94a3a4c4c906` |
| aquasecurity/trivy-action | v0.36.0 | `ed142fd0673e97e23eac54620cfb913e5ce36c25` |
| google/osv-scanner-action | v2.7.0 | `b1d267aea5211fa648d9d442fa64b90dbdcbdd36` |
| hadolint/hadolint-action | v3.5.0 | `06be81baf89a55ffd0e24b8f04a4185738dd3387` |

The repo rule asks for a major tag on first-party actions; this plan pins **everything** by SHA (stricter) so
one rule covers all workflows. The existing `secrets` workflow's `actions/checkout@v4` is bumped in the same task.
`scripts/check_workflows.sh` enforces it: it exits 1 if any `uses:` line lacks a 40-hex SHA or any workflow
contains `continue-on-error` (L3), and runs in the `lint` job.

**Protection (revised 2026-12-04, H2, D-013; revised 2026-12-06, M14, D-018).** A repository ruleset on `main`
requires a pull request and two status check contexts: `ci-gate` (the aggregate job at the end of `ci.yml`) and
`gitleaks` (the job of the `secrets` workflow). The `azure-prod` environment accepts deployments from `main`
only. Both are set by `scripts/protect.sh` with `gh api` (owner's token), run once in T030. The payload fields
are in R-18; how a job's context is named is A-028, verified in T041.

**Manual run.** `deploy.yml` also has `workflow_dispatch`, and `make deploy` is
`gh workflow run deploy.yml --ref main` (R-18).

## R-12 Scanners <!-- Source: spec.md#FR-014, spec.md#SC-007, spec.md#NFR-003 -->

**Decision.**
- Secrets: gitleaks **v8.30.1** via the pinned Docker image (existing `secrets` workflow and hook). Kept off
  `gitleaks-action` v3, whose license is non-MIT and which needs `GITLEAKS_LICENSE` for organizations
  ([gitleaks-action](https://github.com/gitleaks/gitleaks-action)).
- Dependencies: **OSV-Scanner** v2.7.0 on `uv.lock` (pip-audit's action has had no release since 2024-08,
  [releases](https://github.com/pypa/gh-action-pip-audit/releases)).
- Image + Terraform config: **Trivy** via trivy-action **v0.36.0 pinned by SHA**, `exit-code: 1`,
  `severity: HIGH,CRITICAL`, Trivy version set explicitly (never `latest`). tfsec redirects users to Trivy for
  Terraform ([tfsec](https://github.com/aquasecurity/tfsec)).
- Dockerfile lint: hadolint-action v3.5.0.
- Python: ruff 0.17.4, mypy 2.4.1, pytest 9.2.0 ([PyPI](https://pypi.org/)).

**Why Trivy is pinned by SHA and its version explicit.** GHSA-69fq-xp46-6x23 (critical): on 2026-03-19 stolen
credentials were used to publish a malicious Trivy v0.69.4, force-push 76 of 77 trivy-action tags and replace
all setup-trivy tags; malicious Docker Hub images v0.69.5/6 followed on 2026-03-22. Aqua's advice: pin by full
SHA, rotate secrets ([advisory](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)).
GHSA-9p44-j4g5-cfx5 (command injection in trivy-action 0.31.0–0.34.0) is patched in ≥ 0.34.1. The scan jobs get
**no** Azure credentials and `permissions: contents: read`, so a compromised scanner reaches nothing worth
stealing.

**Alternatives.** Checkov (`checkov-action` v12.3139.0): a second IaC scanner overlapping Trivy config.

**Revised 2026-12-04.**
- The Trivy version to pin was not read on 2026-11-09. T005 reads the current release and its advisory status
  and records the version in verification.md (L5; revised 2026-12-06, M12).
- The gitleaks image is pinned by digest as well as tag in `secrets.yml`, the `Makefile` and the pre-commit hook;
  T004 reads the digest with `docker buildx imagetools inspect zricethezav/gitleaks:v8.30.1` (L11).
- `make scan` runs the same scanners locally from their pinned container images: gitleaks, OSV-Scanner on
  `uv.lock`, hadolint on the Dockerfile, Trivy config on `infra/` and Trivy image on `hrbot:dev` (L2). Each
  image is pinned by digest, read with `docker buildx imagetools inspect` in T026 (revised 2026-12-06, L26).
- The deployed digest is scanned inside `deploy.yml` (D-013).

## R-13 Python toolchain and libraries <!-- Source: spec.md#NFR-004 -->

**Decision.** Python **3.12** managed by **uv 0.13.7** (local Python is 3.10.12; uv installs 3.12), lockfile
`uv.lock`, CI `uv sync --locked`. Runtime deps: fastapi 0.162.2, uvicorn 0.54.0, pydantic 2.14.3, openai
3.46.0, azure-identity 1.27.0, numpy 2.5.4, pypdf 7.0.0, httpx 0.28.1. Dev: pytest 9.2.0, ruff 0.17.4, mypy 2.4.1.

**Source.** Versions from each package's PyPI JSON (`https://pypi.org/pypi/<pkg>/json`) and
[uv releases](https://github.com/astral-sh/uv/releases). pypdf 7.0.0 is a new major (2026-11-06); its
changelog is checked in T011 before PDF parsing is written (notes go to verification.md). `azure-monitor-opentelemetry` is a runtime
dependency too (R-14); its version is read in T005 (A-017) and added to `pyproject.toml` in T042.

## R-14 Observability <!-- Source: spec.md#FR-008, spec.md#NFR-006 -->

**Decision.** Log Analytics workspace (PerGB2018) + workspace-based Application Insights; the app emits
OpenTelemetry traces and JSON logs via the Azure Monitor OpenTelemetry distro (A-017). The workspace gets a
**daily cap of 0.1 GB** so a log storm cannot exceed the free allowance.

**Rationale.** Analytics Logs ingestion $2.76/GB in eastus2; "the first 5 GB/month per billing account … are
free"; 31 days retention included, 90 days for workspace-based App Insights data
([monitor pricing](https://azure.microsoft.com/en-us/pricing/details/monitor/),
[cost logs](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/cost-logs)).

## R-15 Identities <!-- Source: spec.md#NFR-002 -->

**Decision.**
- **`id-llmlab-app`** (user-assigned managed identity) on the container app: Cognitive Services OpenAI User on
  the OpenAI account only. User-assigned so the role exists before the app's first revision starts.
- **`id-llmlab-deploy`** (user-assigned managed identity with a GitHub federated credential): Contributor
  **scoped to `rg-stf-llm-landing-lab`**, Storage Blob Data Contributor on the state container, and Role Based
  Access Control Administrator on the RG constrained to assigning Cognitive Services OpenAI User (A-018).
  Never subscription scope (security rule). **Revised 2026-12-04 (H1, D-012):** it also holds Cognitive Services
  OpenAI User on the OpenAI account, assigned by `infra/platform`, because the deploy job embeds the corpus
  and API keys are off. The ingest step retries for up to 10 minutes while the assignment propagates (R-02).
- **Eval principal (optional; M1, D-012).** `infra/platform` takes `eval_principal_object_id` (default empty,
  from the GitHub secret `EVAL_PRINCIPAL_OBJECT_ID`) and, when set, assigns Cognitive Services OpenAI User on
  the account to it. This is the owner's own Entra object id, so the owner can run `make ingest` and
  `make eval` with `PROVIDER=azure` after `az login`. No role is granted to people by hand.
- **Entra app registration `llmlab-api`**: the API audience for built-in auth. Created by the bootstrap script
  (the deploy identity has no Microsoft Graph rights).

**Rationale.** User-assigned identities can be granted access before the app exists, "typical in IaC
scenarios" ([image pull with MI](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull),
[managed identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity)); federated
credentials work on user-assigned identities
([UAMI trust](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-create-trust-user-assigned-managed-identity)).
No Key Vault: there are no runtime secrets (every call uses managed identity), so a vault would hold nothing.

## R-16 Idle-month cost <!-- Source: spec.md#NFR-005, spec.md#SC-010 -->

See plan.md § Cost for the table. Every line is from R-03..R-14; total ≈ **$0.01 / month idle** (≤ $5.08 with
the ACR fallback), far under the $30 target. The two-root split, the extra role assignments and the ruleset add
no billable resource.

## R-17 Changes after the 2026-12-04 analysis <!-- Source: analysis/cross-artifact-analysis-2026-12-04.md -->

| Finding | Change | Where |
|---|---|---|
| H1 | two Terraform roots, apply order platform → image → app; deploy identity gets the data-plane role | R-10, R-15, D-012 |
| H2 | the deployed digest is scanned in `deploy.yml`; ruleset on `main`; environment limited to `main` | R-11, R-12, D-013 |
| M1 | optional eval principal; the owner runs the Azure eval locally | R-15 |
| M2 | OTel export gets its own task and dependency | R-13, tasks T042 |
| M3 | token flow and identifier URI | R-05, A-019, A-020, A-024 |
| M4 | `latest-<mode>` report alias; which reports are committed | plan § Evaluation, data-model |
| M5 | memory keyed by principal + conversation id; how memory is used | D-014, plan § Conversation memory |
| M6 | bootstrap tags all it creates; `owner` tag value | plan § Azure resources, A-023 |
| M7 | capability drop and `no-new-privileges` | R-06, A-021 |
| M8 | plan JSON never committed | R-10 |
| M9 | GHCR package visibility | R-06, A-022 |
| M10 | latency assertion, SC-007 check, teardown rehearsal | plan § Test strategy, D-015 (since superseded by D-017) |
| M11 | `iac` job moves to the Terraform task | tasks T026, T028 |
| L1..L12 | see plan.md § Analysis follow-up | plan.md |

---

## R-18 Changes after the second 2026-12-04 analysis <!-- Source: analysis/cross-artifact-analysis-2026-12-04-2.md -->

Facts in this section were read on **2026-12-06**. Where a page did not state something, it is an assumption
(A-025..A-031), not a fact.

**Teardown must release two names (H3, D-017).**
- Azure OpenAI: "Once you delete a resource, you can't create another one with the same name for 48 hours."
  Purging needs `Microsoft.CognitiveServices/locations/resourceGroups/deletedAccounts/delete`; with Contributor
  the role must be at subscription level
  ([recover or purge](https://learn.microsoft.com/en-us/azure/ai-services/recover-purge-resources)). The CLI has
  `az cognitiveservices account purge` (`--location`, `--name`, `--resource-group`) and
  `az cognitiveservices account list-deleted`
  ([az cognitiveservices account](https://learn.microsoft.com/en-us/cli/azure/cognitiveservices/account)). The
  page does not say whether a purge works after the resource group is gone, so teardown deletes and purges the
  account **before** it deletes the group (A-025).
- Log Analytics: a deleted workspace is soft-deleted and its name is reserved for 14 days; "Permanent deletion
  releases the workspace name for reuse without waiting for the 14-day soft-delete period to end"; a workspace
  deleted together with its resource group is in the soft-delete state, and "If the workspace is in a
  soft-delete state, recover the workspace before you permanently delete it"
  ([delete workspace](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/delete-workspace)). So the
  permanent delete also has to happen before the group delete:
  `az monitor log-analytics workspace delete --force true` ("Deletes the workspace without the recovery
  option", [az monitor log-analytics workspace](https://learn.microsoft.com/en-us/cli/azure/monitor/log-analytics/workspace#az-monitor-log-analytics-workspace-delete)) (A-026).
- Storage account: the recovery page lists as a condition that "A new storage account with the same name has
  not been created since the original account was deleted"
  ([recover a storage account](https://learn.microsoft.com/en-us/azure/storage/common/storage-account-recover)),
  which implies the name can be reused; no waiting period is stated (A-027).
- The purge permission is the owner's, through their own subscription role. The rule "never Owner or
  Contributor at subscription scope" is about the identities this project creates; neither of them runs teardown.
- Alternative considered: a random suffix in the two names so a re-deploy never collides. Rejected: the 48-hour
  and 14-day leftovers would still exist after a "clean" teardown, and `infra/app` finds platform resources by
  a name both roots can compute.

**Verification results live outside the plan artefacts (M12, D-019).** The plane hashes plan.md and research.md when
the plan phase completes, and `stf_verify` reports a later edit as drift. T005, T006, T011 and T041 therefore
write to `specs/001-llm-landing-lab/verification.md` (owner's choice on 2026-12-06 over plane evidence only):
one row per assumption or value with `verified` / `failed` / `replaced`, the date, the source URL or command,
and, for a failed assumption, which fallback from this file was applied. Later tasks read values from there
(the Trivy and `azure-monitor-opentelemetry` versions, the chat price, the capacities the quota allows, what
Container Apps enforces, the pypdf notes, the ruleset payload source). A failed assumption **without** a
fallback named here stops the task; the plan phase is reopened on purpose.

**Plan assertions per root (M13).** See plan.md § CI/CD "Plan assertions". On a first apply the OpenAI
account's id is not known at plan time, so a role assignment's `scope` is unknown in the plan JSON; the
assertion then checks the `configuration` block, which names the resource the scope expression refers to.

**Required checks (M14, D-018).**
- A ruleset's `required_status_checks` rule takes `required_status_checks[].context`, "The status check context
  name that must be present on the commit", plus `strict_required_status_checks_policy`; the `pull_request` rule
  requires `dismiss_stale_reviews_on_push`, `require_code_owner_review`, `require_last_push_approval`,
  `required_approving_review_count` and `required_review_thread_resolution`
  ([REST rules](https://docs.github.com/en/rest/repos/rules)).
- "Successful check statuses are `success`, `skipped`, and `neutral`", and the page advises: "Use `always()`
  with `needs` for required checks that depend on other jobs"
  ([troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)).
  A job whose needed job failed is skipped unless it has a condition that lets it run
  ([workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). Hence
  `ci-gate` uses `if: always()` and inspects `needs.*.result`.
- Neither page says how the context of an Actions job is named (A-028).
- Owner's choice on 2026-12-06: one aggregate `ci-gate` job, not an explicit list. `protect.sh` is run once.

**Manual deploy and concurrency (L18).** `gh workflow run [<workflow-id> | <workflow-name>] --ref <branch>`;
"The given workflow file must support an `on.workflow_dispatch` trigger in order to be run in this way"
([gh workflow run](https://cli.github.com/manual/gh_workflow_run)). With a `concurrency` group, a new run waits
for the running one; `cancel-in-progress: true` is what cancels a running job, so it stays `false`
([workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).

**Tags in bootstrap (L13).** `az role assignment create` and `az identity federated-credential create` have no
`--tags` parameter ([role assignment](https://learn.microsoft.com/en-us/cli/azure/role/assignment#az-role-assignment-create),
[federated credential](https://learn.microsoft.com/en-us/cli/azure/identity/federated-credential#az-identity-federated-credential-create)).
The tag check covers `az group create`, `az storage account create` and `az identity create`.

**Application Insights connection string (L27).** "Ikey unique identifiers aren't security tokens or security
keys"; the page points to Microsoft Entra authenticated ingestion for those who need to protect telemetry
([connection strings](https://learn.microsoft.com/en-us/azure/azure-monitor/app/connection-strings)). It does
not classify the whole connection string, so that is A-029. The value never enters git either way: Terraform
reads it from the resource and sets it on the container app.

**Public ids in `infra/` (L25).** Role assignments use `role_definition_name`. The Azure CLI's public client id
(A-020) is the only GUID `infra/` needs; it is kept in `infra/public-ids.txt` with its documentation URL, and
the GUID check in T028 excludes the ids listed there.

| Finding | Change | Where |
|---|---|---|
| H3 | teardown force-deletes the workspace, deletes and purges the OpenAI account, then deletes the group | plan § Azure resources, D-017, A-025..A-027 |
| M12 | verification.md | this section; tasks T005, T006, T011, T041 |
| M13 | plan → assert → apply in both deploy jobs; per-root expectations | plan § CI/CD |
| M14 | `ci-gate`; contexts `ci-gate` and `gitleaks`; one run of `protect.sh` | R-11, plan § CI/CD, D-018, A-028 |
| M15 | runtime settings listed and checked; `openai_endpoint` output | plan § Azure resources |
| L13..L32 | see plan.md § Analysis follow-up 2 | plan.md |

---

## R-19 Changes after the 2026-12-06 analysis <!-- Source: analysis/cross-artifact-analysis-2026-12-06.md -->

Facts in this section were read on **2026-12-07**. Three items that the analysis listed from memory are
assumptions (A-032..A-034), not facts.

**Scanner exceptions (L49, D-021).** Owner's choice on 2026-12-07: every exception is listed, has a reason and
expires; unfixed findings are not skipped as a class.
- Trivy. A plain `.trivyignore` takes one id per line, comment lines (the page's example starts with
  `# Accept the risk until 2023-01-01`) and an expiry (`CVE-2019-14697 exp:2023-01-01`); it is supported for
  vulnerabilities, misconfigurations and secrets, not licenses. The YAML form (`.trivyignore.yaml`, fields `id`,
  `paths`, `purls`, `expired_at`, `statement`) is marked "EXPERIMENTAL" ("This feature might change without
  preserving backwards compatibility") and must be given with `--ignorefile`, so the plain file is used.
  `--ignore-unfixed` "is a shorthand of `--ignore-status affected,will_not_fix,fix_deferred,end_of_life`" and
  applies to the vulnerability scanner only; it stays off
  ([filtering](https://trivy.dev/latest/docs/configuration/filtering/); the page read describes v0.67.2 and
  carries a banner that it is not the latest version, so T005 re-reads it for the version it pins).
- trivy-action inputs: `trivyignores` ("comma-separated list of relative paths within the repository to one or
  more `.trivyignore` files, or a single `.trivyignore.yaml` file"), `ignore-unfixed` (Boolean, default
  `false`), `version` ("Trivy version to use, e.g. `latest` or `v0.77.0`")
  ([trivy-action](https://github.com/aquasecurity/trivy-action)). Every Trivy step sets `version` (L45) and
  `trivyignores: .trivyignore`.
- OSV-Scanner. "place an osv-scanner.toml file in the scanned file's directory"; it "does not propagate to
  child directories". An entry is `[[IgnoredVulns]]` with `id`, an optional `effectiveUntil` ("Optional
  exception expiry date, after which the ignore will no longer apply") and an optional `reason`; ignoring an id
  also ignores its aliases. The page has no option to ignore findings that lack a fixed version
  ([configuration](https://google.github.io/osv-scanner/configuration/)). `uv.lock` is at the repo root, so
  the file is `osv-scanner.toml` at the root. Both fields are optional for the tool; `check_workflows.sh` makes
  them required here.
- hadolint. Rules are ignored in `.hadolint.yaml` (`ignored:` list), with `--ignore`, or inline with
  `# hadolint ignore=DL3006` above the statement; "Comments are allowed after the `ignore=...`, you need an
  extra `#`". There is no reason or expiry field ([hadolint](https://github.com/hadolint/hadolint)). Hence
  inline only, with the reason after the second `#`; T040 reviews them because nothing can expire them.
- The 90-day limit and the "one entry per finding" rule are this project's policy, not a tool feature.
  `check_workflows.sh` enforces them. An entry that has expired is simply no longer applied by Trivy and
  OSV-Scanner, so the job fails again without any extra check.

**HR-domain gate (M17, D-020).** Owner's choice on 2026-12-07: refuse only when the keyword check and the
similarity check both miss. Nothing here depends on an external fact. The thresholds are measured, not
assumed: the stub value in T023, the Azure value in T044, both on the `dev` half of
`eval/sets/domain-v1.jsonl`. The starting Azure value `-1.0` is below any cosine similarity, so before T044 the
similarity signal cannot refuse a question and the first deploy's smoke check cannot fail on it. The three
limits of the check (no on-topic refusal, no off-topic answer, at least half of the off-topic questions refused
by the gate) are this plan's targets for a 6 + 6 case test half; they are not a statistical claim, and `docs/02`
says so.

**Planted documents (M16).** A rule of the ingest walk, not a fact from a source: directories below the corpus
root whose name starts with `_` are skipped.

**Fallback switch (L37, L38, D-022).** One list (`a014`, `a018`) drives bootstrap, both Terraform roots and the
plan assertions. It is a committed file, `infra/fallbacks.txt`, not a GitHub repository variable: the page read
for variables on 2026-12-07
([variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)) did not
state what an unset `vars` value evaluates to, and a file needs no such fact and shows the choice in git.
Pushing one built image to two registries keeps one digest only when the same manifest is pushed; the `image`
job therefore builds once and pushes that image to both names. Whether Contributor on the group is enough to push
to ACR was not read, so bootstrap assigns AcrPush explicitly.

**Local tools (L46).** `shellcheck` and `yq` are not installed on the implementation machine (`command -v`
finds neither; uv, gh, az, docker, jq and terraform are present). They run from container images pinned by
digest, the pattern `make scan` already uses. The image tags are chosen in T003 from the current stable
releases and written as `tag@sha256:…`.

**Freeze test (L35).** `git diff --quiet` exits 0 on an untracked file that changed (reproduced in the third
analysis). The plane records the sha256 of plan.md and research.md in `.stf/export/specs.json` when the plan
phase completes, so the tests compare `sha256sum` with that file.

**`git check-ignore -q` (L34).** With more than one path it fails: `fatal: --quiet is only valid with a single
pathname`, exit 128 (reproduced in the third analysis). One call per path.

| Finding | Change | Where |
|---|---|---|
| M16 | the ingest walk skips `_`-directories; a test proves it | plan § Ingest; tasks T011, T012 |
| M17 | gate rule, per-provider `DOMAIN_THRESHOLD`, domain set, `hrbot domain-check`, limits | plan § Guardrails; data-model.md; D-020; tasks T045, T022, T023, T044 |
| L37, L38 | one fallback list; `a014` creates the registry and its role assignments in bootstrap | plan § Azure resources "Fallback switch"; D-022 |
| L49 | exception files, reasons, 90-day expiry, enforced by `check_workflows.sh` | plan § Security controls; D-021 |
| L33..L36, L39..L48, L50 | see plan.md § Analysis follow-up 3 | plan.md |
| Not scored | three new assumptions | A-032..A-034 |

---

## R-20 Changes after the first Azure deployment <!-- Source: D-026, verification.md -->

Facts in this section were observed on **2026-12-14 to 2026-12-21**, in the deploys of Phase 7 (T030, T043).
The owner asked for these corrections on 2026-12-21; the plan phase was reopened for them (D-026). Each
replaces a statement of an earlier section, which is marked where it stands.

**Five tags (corrects the three tags of plan § Azure resources; M6).** The first subscription that was tried
enforces tag policies: bootstrap was denied until its resources carried `product_line` and `environment`. The
owner gave the values `central` and `development` on 2026-12-14. The lab was then deployed to another
subscription, which has no such policy, and keeps the two tags so that it can run in either. Bootstrap takes
`--product-line` and `--environment`; `infra/platform` and `infra/app` have variables of the same names;
`tests/iac` and `scripts/smoke.sh` check all five. Observed: smoke check 5 of 6 passes on every resource of the
group (deploy run 50911685862).

**Immutable OIDC subject (corrects R-11).** The first deploy failed at `azure/login` with `AADSTS700213`: the
token's subject did not match `repo:cjsy2001/llm-landing-lab:environment:azure-prod`. A repository created
after 2026-07-15 presents an immutable subject that carries the owner id and the repository id:
`repo:OWNER@<owner id>/REPO@<repo id>:environment:NAME`
([OIDC reference](https://docs.github.com/en/actions/reference/security/oidc), "Immutable subject claims").
Bootstrap reads both ids from `https://api.github.com/repos/<owner>/<repo>` and builds the subject; the ids are
public and are not committed. Observed: `azure/login` succeeds in every deploy since.

**Generated alert rule (applies and narrows the A-023 fallback).** A-023 failed in T006 and its fallback said
"Terraform manages or disables" such resources. Disabling was tried: with
`application_insights { disable_generated_rule = true }` the provider writes to the rule, which is linked to
the action group "Application Insights Smart Detection" outside the resource group, and the deploy identity got
`403 LinkedAuthorizationFailed`. A role outside the group would break the scope rule of R-15, so the setting is
not used. `scripts/tag_generated.sh` copies the resource group's tags onto every untagged
`microsoft.alertsmanagement/smartDetectorAlertRules` resource with `az tag update --operation Merge`, after each
apply. Limit: Azure creates the rule some minutes after the component (about 15 in the first deploy), so after
a deploy onto an empty group the rule is untagged until the next deploy; SC-008 is checked by the smoke step,
which then does not see the rule yet.

**GHCR package visibility (corrects R-06 "Package visibility", M9).** A-022 was verified from GitHub's
documentation in T006 ("When you first publish a package, the default visibility is private"). In this lab the
package `ghcr.io/cjsy2001/llm-landing-lab` was anonymously pullable after the first `image` job, and the first
`app` job pulled it, without any owner action. Why it was public is not established; that is an
**Assumption** left open, not a fact about GHCR. The owner step is therefore removed from the plan and kept as a
remedy: if `app` cannot pull the image, the visibility is changed on the package's own settings page
(`https://github.com/users/<owner>/packages/container/<name>/settings`), not in the repository settings.

## Assumptions (new in plan; each is verified by the named task before use)

The task records `verified`, `failed` or `replaced` for each id in verification.md. When an assumption fails,
the fallback written in its row is applied and noted there; these rows are not edited.

| ID | Assumption | Verified by |
|---|---|---|
| A-009 | `azurerm` 5.13 can create a custom content-filter (RAI) policy with document attack detection (e.g. `azurerm_cognitive_account_rai_policy`); otherwise use `azapi`. | T006 |
| A-010 | gpt-5.4-mini GlobalStandard per-token price in eastus2 (not read yet). Excluded from the idle target either way. | T005 |
| A-011 | Container Apps built-in auth has no separate charge (none listed). | T005 |
| A-012 | The auth sidecar forwards the validated principal to the app in `X-MS-CLIENT-PRINCIPAL` (App Service behaviour; Container Apps docs to confirm). | T006 |
| A-013 | Container Apps lets the app run with a read-only root filesystem plus an `EmptyDir` mount for `/tmp`; if not, the image still runs non-root with no write paths outside `/tmp`. See A-021 for capabilities. | T006 |
| A-014 | Container Apps pulls a public `ghcr.io` image with no registry credentials. Fallback: ACR Basic (≈ $5.07/mo) + `id-llmlab-app` AcrPull; bootstrap creates the registry, the identity and the AcrPull and AcrPush assignments (plan § Azure resources "Fallback switch", value `a014`; R-19). | T006 |
| A-015 | `azurerm` does not model Container Apps `authConfigs`, so `azapi_resource` (`Microsoft.App/containerApps/authConfigs`) is used. | T006 |
| A-016 | The azurerm backend locks state with a blob lease (both docs say only "native" / "automatically locked"). | T006 |
| A-017 | `azure-monitor-opentelemetry` (version not yet read) supports Python 3.12 and FastAPI auto-instrumentation. | T005 |
| A-018 | An RBAC Administrator assignment can be conditioned to one role definition (ABAC "constrain roles"). If not: the deploy identity gets no RBAC Administrator role; bootstrap also creates `id-llmlab-app` and assigns Cognitive Services OpenAI User at RG scope to the app identity, the deploy identity and (with `--eval-principal`) the owner, because the account does not exist yet at bootstrap; `infra/platform` reads the identity as data and creates no role assignment (plan § Azure resources "Fallback switch", value `a018`). | T006 |
| A-019 | Built-in auth accepts an app-only token that `id-llmlab-deploy` gets with `az account get-access-token --resource api://<app client id>` when its client id is in `allowedApplications`. Fallback: the authenticated smoke check is run by the owner in T030 instead of in the deploy job. | T006 |
| A-020 | The Azure CLI can get a user token for the API once bootstrap pre-authorizes the CLI's public client id for scope `ask` (the id is read from Microsoft's docs in T006, not from memory). Fallback: bootstrap creates a small public client app registration for readers. | T006 |
| A-021 | Container Apps has no setting for dropped capabilities or `no-new-privileges`; what its sandbox enforces is read from the docs. The result is recorded in verification.md and docs/02. | T006 |
| A-022 | A package pushed to GHCR for the first time is private, and its visibility is changed by the owner in the package settings. | T006 |
| A-023 | Application Insights and Container Apps create no untagged companion resources in the RG. If they do, Terraform manages or disables them so SC-008 holds. Failed in T006; the generated alert rule is tagged by `scripts/tag_generated.sh` instead (R-20). | T006 |
| A-024 | The default tenant policy accepts `api://<app client id>` as an identifier URI. | T006 |
| A-025 | `az cognitiveservices account purge -l eastus2 -g <rg> -n <name>` purges an account that was deleted while its resource group still exists, and the name is then free at once. Fallback: none needed for correctness; if the purge is refused, the next deploy waits 48 hours, and T043 records that. | T006 (`az cognitiveservices account purge --help` and the purge page), proven in T043 |
| A-026 | `az monitor log-analytics workspace delete --force true` succeeds while App Insights and the Container Apps environment still point at the workspace. Fallback: teardown deletes those two first. | T006, proven in T043 |
| A-027 | A storage account name can be used again right after the account is deleted with its resource group. Fallback: bootstrap retries the create for up to 10 minutes. | T006, proven in T043 |
| A-028 | The status check context of a GitHub Actions job without `name:` is its job id (`ci-gate`, `gitleaks`). Fallback: `protect.sh` uses the names printed by `gh api repos/{owner}/{repo}/commits/<sha>/check-runs`. | T041 (reads the check runs of a `main` commit) |
| A-029 | The Application Insights connection string is not a credential (the docs say so for the instrumentation key only). Fallback: pass it as a Container Apps secret reference, or use Entra-authenticated ingestion with `id-llmlab-app`. | T006 |
| A-030 | `az monitor app-insights query` (extension `application-insights`) can count requests for `appi-llmlab` with the owner's login. Fallback: the same KQL in the portal, with the result pasted into the task evidence. | T006 |
| A-031 | gpt-5.4-mini accepts `temperature = 0` on Chat Completions. Fallback: the parameter is omitted and the report header records `"default"`. | T006 |
| A-032 | A token for `api://<app client id>` can only be issued when the `llmlab-api` app has a service principal in the tenant, and creating one (`az ad sp create --id <app client id>`) is harmless if it is not needed. Bootstrap creates it either way. Deleting the app registration also removes the service principal; fallback: teardown step 4 deletes the service principal first. | T006 (with the A-019 and A-020 reading) |
| A-033 | `az consumption budget create` cannot set notification recipients, and a `PUT` on `Microsoft.Consumption/budgets` through `az rest` can (`notifications.<name>.contactEmails`). Fallback: bootstrap runs with `--no-budget` and the owner creates the alert in the portal. | T006 |
| A-034 | `az cognitiveservices account delete` succeeds on an account that still has deployments and a custom RAI policy. Fallback: teardown deletes the two deployments and the policy first (plan § Azure resources "Teardown"). | T006 (the purge page), proven in T043 |
