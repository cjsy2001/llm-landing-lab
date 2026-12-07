# Cross-artifact analysis: LLM Landing Lab

> seq: 001 · run analyze-001-20261204-1 · 2026-12-04 · fresh session (handoff H-001)
> inputs: spec.md, research.md, plan.md, data-model.md, contracts/api.md, tasks.md, `.claude/rules/*`,
> the existing `Makefile`, `.gitignore`, `.github/workflows/secrets.yml`, plane decisions D-001..D-011

## Result

| | |
|---|---|
| Health score | **28 / 100** |
| Findings | 0 Critical · **2 High** · 11 Medium · 12 Low |
| Gate | **Fails** (needs ≥ 80 and 0 High) |
| Earliest phase at fault | **plan** (spec.md needs no change) |

Scoring: 100 − 2×8 (High) − 11×4 (Medium) − 12×1 (Low) = 28.

The spec is sound and every FR has a task. The failures are in the deployment design (plan § CI/CD, § Azure
resources, research R-15) and in tasks that inherit it. Phases 1 to 6 of tasks.md (local, stub-provider work)
are almost unaffected.

## What holds

- Coverage: FR-001..FR-019 each have at least one task; all 40 tasks cite an FR and carry `{tier/effort}`.
- Forward references in research.md (T005, T006, T011) match tasks.md.
- Pinning every action by SHA is stricter than `.claude/rules/security.md`, not in conflict with it.
- No `[NEEDS CLARIFICATION]`, TODO or TBD markers remain.
- D-005..D-011 and ALT-012..ALT-020 are on the plane and match plan.md and research.md.
- Region, subscription and prefix come from D-002; nothing is guessed. The idle cost table exists (SC-010).
- No Owner or Contributor at subscription scope; Contributor is RG-scoped.

## Findings

| ID | Sev | Pass | Where | Finding | Suggested fix |
|---|---|---|---|---|---|
| H1 | High | underspecification | plan § CI/CD `deploy.yml`; R-15; T029, T030 | **The first deploy cannot run as ordered.** `deploy.yml` ingests with `PROVIDER=azure` before `terraform apply`, but the OpenAI account and the `embed` deployment are created by that apply. The container app needs the image digest, the image needs the index, and the index needs the deployment. Also, `id-llmlab-deploy` has no data-plane role on the OpenAI account (R-15 gives it Contributor, Storage Blob Data Contributor and constrained RBAC Administrator), and local auth is off, so the ingest call would be refused even on later runs. | Split the apply: stage A creates the OpenAI account, deployments and role assignments; then ingest and image build; stage B creates the container app with the digest. Grant `id-llmlab-deploy` Cognitive Services OpenAI User on the account (the A-018 condition already allows assigning that role). Amend D-011. |
| H2 | High | invariants | plan § CI/CD; spec US5; NFR-003 | **The deployed image is never scanned and deploy is not gated on the scans.** US5 says CI "builds, scans, and deploys". `deploy.yml` is a separate workflow on push to `main` that builds its own image (with a different index) and applies it; nothing makes it wait for `ci.yml`, and no task sets branch protection or required checks, so "every job is required" is not enforced anywhere. | Run hadolint, Trivy image scan and OSV-Scanner inside `deploy.yml` on the digest that is deployed, before the apply (scan steps before `azure/login`, or a credential-free job that the deploy job `needs`). Add a task that configures branch protection, required checks and the `azure-prod` environment. |
| M1 | Medium | underspecification | T030, T034; SC-003, SC-004 | The Azure evals are run by the owner locally (`make eval … PROVIDER=azure`), but no step gives the owner a data-plane role on the OpenAI account, and no step builds a local index with Azure embeddings (the stub index has another provider id and dimension, which "fails loudly"). | Say where the Azure eval runs (a workflow job with the deploy identity, or locally) and add the role and the ingest step to that task. |
| M2 | Medium | coverage | plan layout `telemetry/otel.py`; NFR-006; R-13, R-14 | `otel.py` and the Azure Monitor OpenTelemetry export have no task (T016 writes `trace.py` only), and `azure-monitor-opentelemetry` is not in the R-13 dependency list. App Insights would be created and receive no traces. | Add a task (tests first) for the OTel export and the dependency, after T005 confirms A-017. |
| M3 | Medium | underspecification | R-05; plan § Azure resources; T027, T029 | How a caller gets a token for `api://llmlab-api` is not designed: `smoke.sh` needs an authenticated request from the deploy identity, and a reader needs one from the az CLI. Client authorization on the app registration, the allowed issuer or tenant, and whether the tenant accepts the identifier URI `api://llmlab-api` are not stated and not listed as assumptions. | Add the token flow to plan § Azure resources and bootstrap; add an assumption for the identifier URI format, verified in T006. |
| M4 | Medium | inconsistency | T021, T030, T034, T036; data-model EvalReport; `.gitignore` | Tasks read `eval/reports/latest-rag.json` and `latest-agentic.json`, but the plan and data model only define `<run_id>.json`. Whether reports are committed is not stated; T036's `git diff --exit-code docs/04-results.md` and the doccheck job need them in the repo. `data/index/` is also not in `.gitignore`. | Define the `latest-<mode>.json` alias, state which reports are committed, and ignore `data/index/`. |
| M5 | Medium | invariants | plan § Conversation memory, § RAG; FR-005 | The plan stores turns but never says how they are used in retrieval or the prompt. In Azure the memory is keyed only by a client-supplied `conversation_id`, so one authenticated caller can continue another caller's conversation by sending its id. | State the use (for example, the last N turns in the answer prompt) and key the memory by principal plus conversation id. |
| M6 | Medium | inconsistency | T027; SC-008; azure rule on tags | Bootstrap tags the RG only. The state storage account and `id-llmlab-deploy` are created by bootstrap in the same RG, so the SC-008 check in `smoke.sh` ("every resource has the three tags") fails on them. The source of the `owner` value is not defined either. | Bootstrap tags everything it creates; define `owner` as a bootstrap argument and a Terraform variable. |
| M7 | Medium | invariants | plan § Security controls; NFR-002; security rule | NFR-002 and the rule ask for dropped capabilities and `no-new-privileges`. The plan says "no caps added" and is silent on `no-new-privileges`; whether Container Apps exposes either is neither verified nor listed as an assumption. T025's local `docker run` test sets neither flag. | Add an assumption (verified in T006) on what the platform enforces, record the outcome in plan § Security controls, and add `--cap-drop ALL --security-opt no-new-privileges` to the T025 test. |
| M8 | Medium | invariants | T028 `tests/iac/test_plan.py` | The IaC test runs "against a saved plan JSON". A real `terraform show -json` plan contains the subscription and tenant ids; committing it breaks D-002 (the subscription ID is never committed) in a public repo. | Generate the plan JSON in the job and keep it out of git, or commit a scrubbed fixture with placeholder ids and a check that enforces the scrub. |
| M9 | Medium | underspecification | D-008; T029 | A package pushed to GHCR for the first time is private by default; the credential-free pull in D-008 needs it public. No task changes the visibility. A-014 covers only "public pull works". | Add the visibility step (owner action) to T030 and to bootstrap's printed instructions. |
| M10 | Medium | coverage | SC-007, SC-009, NFR-007 | No task's test proves these. SC-009: T027 is tested only by shellcheck and a dry run, and teardown is never executed. SC-007: no task checks the `main` run. NFR-007: the report has `p95_latency_ms` but nothing compares it with 8 s / 25 s. | Add a latency assertion to `check_eval.py` (T030, T034), an SC-007 check to T030 or T040, and decide when teardown is exercised (for example, a teardown and re-deploy rehearsal before `stage-2`). |
| M11 | Medium | inconsistency | T026 vs T025, T028 | T026 is marked `[P]` but edits `ci.yml`, as T025 does, and its `iac` job validates `infra/`, which only exists after T028. CI is red on every PR in between. | Move the `iac` job into T028 (or after it) and drop `[P]`. |
| L1 | Low | inconsistency | plan § Ingest vs data-model | Chunk id is `sha256(document_id + text)` in the plan and `sha256(document_id \|\| '\n' \|\| text)` in the data model; two identical chunks in one document collide on the primary key. | One formula; include the ordinal or de-duplicate. |
| L2 | Low | inconsistency | plan § Repository layout; T003, T010, T020, T028, T033, T040 | The layout omits `scripts/check_data.py`, `scripts/check_eval.py`, `tests/iac/` and the planner prompt path. Makefile target lists differ between plan and T003 (`help`, `gitleaks`, `smoke-local`, `tf-*`). `make scan` is used by T040 but no task defines what it runs. | Align the lists; define `make scan`. |
| L3 | Low | ambiguity | T004 tests | The `grep -En` check prints matches and cannot fail on an unpinned `uses:` line; `grep -c` over several files prints per-file counts. | Invert the check: fail if any `uses:` line lacks a 40-hex SHA. |
| L4 | Low | inconsistency | T005, T006 | Both are `[P]` and both edit research.md and plan.md. T006's test requires notes on A-010, A-011 and A-017, which T005 owns. | Drop one `[P]`; scope T006's test to its own assumptions. |
| L5 | Low | ambiguity | plan § RAG, § Ingest, § Azure resources; T021, T025 | Unquantified values: `<stub baseline>`, `RELEVANCE_THRESHOLD` ("tuned on the eval set", with no task, and tuned on the set it is scored on), "capacity per quota", "800 tokens approximated by characters", the Trivy version. | Give numbers or name the task that sets them. |
| L6 | Low | inconsistency | SC-007; plan § Test strategy | SC-007 expects gitleaks in "the CI workflow"; gitleaks runs in `secrets.yml`, and the plan's check looks at `ci.yml` only. | Check both workflows. |
| L7 | Low | inconsistency | R-16, plan § Cost, § Phases; spec header | Idle total is "$0.01–0.10" in R-16 and "≈ 0.01" in the plan. The plan has 9 phases, tasks.md has 10. The plan puts the trace model in Foundational, tasks.md in Phase 4 (T016). spec.md still says `status: draft`. | Align. |
| L8 | Low | underspecification | plan § Provider interface; T020, T021 | How the stub provider answers the judge prompt is not defined; T019 makes a malformed judge score an error, so the stub smoke eval may fail. | Script the stub judge, or skip judge metrics on the stub. |
| L9 | Low | underspecification | plan § Agent loop; T016, T032, T033 | Parsing `X-MS-CLIENT-PRINCIPAL` is in the plan's `api/app.py` row but in no task's steps before the agent needs it; the header must be ignored outside Azure. | Add it to T016 or T033 with a test. |
| L10 | Low | underspecification | T001, T018, T030, T031, T035 | Tasks that need the owner (sudo, Azure login, GitHub secrets, tag pushes, merging to `main` before each tag) are not marked. Tagging "at the merged commit" means at least three merges during implementation. | Mark them and state the merge points in the plan § Phases. |
| L11 | Low | invariants | `secrets.yml`, `Makefile`; R-06, R-12 | The gitleaks image is pinned by tag on Docker Hub, while R-12 cites malicious Docker Hub images as the reason for SHA pins. How the release build pins the base image by digest is not described. | Pin gitleaks by digest; describe the release digest step in T025. |
| L12 | Low | duplication | plan, research R-02, T024; R-11, R-12, D-010 | The OpenAI client snippet and the SHA-pin rule are each stated in three places. They agree today. | Keep one source and reference it. |

## Handoff watch points

| Watch point from H-001 | Outcome |
|---|---|
| Tasks cite FRs only; SC and NFR coverage | SC-001..006, 008, 010..012 are reached through test commands. SC-007, SC-009 and NFR-007 are not (M10); NFR-006 is partial (M2). |
| research.md forward references | Match tasks.md. See L4 for the T005/T006 overlap. |
| SHA pinning vs the security rule | No contradiction. |
| Stage tag tasks depend on the user | True, and wider than the tag pushes (L10). |

## Next step

Reopen **plan**. Revise plan § CI/CD, § Azure resources and § Security controls and research R-15 (amending
D-011), then regenerate the affected tasks (mainly Phases 7 and 9, plus T004, T005, T006, T016, T021) and
re-run analyze in a fresh session.
