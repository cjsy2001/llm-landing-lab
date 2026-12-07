# Cross-artifact analysis 2: LLM Landing Lab

> seq: 001 · run analyze-001-20261204-2 · 2026-12-04 · fresh session (handoff H-003)
> inputs: spec.md, research.md (R-01..R-17), plan.md, data-model.md, contracts/api.md, tasks.md (44 tasks),
> `.claude/rules/*`, the existing `Makefile`, `.gitignore`, `.githooks/pre-commit`,
> `.github/workflows/secrets.yml`, plane decisions D-001..D-016, the first report
> (`cross-artifact-analysis-2026-12-04.md`, 28/100)

## Result

| | |
|---|---|
| Health score | **56 / 100** |
| Findings | 0 Critical · **1 High** · 4 Medium · 20 Low |
| Gate | **Fails** (needs ≥ 80 and 0 High) |
| Earliest phase at fault | **plan** (spec.md needs no change) |

Scoring: 100 − 1×8 (High) − 4×4 (Medium) − 20×1 (Low) = 56.

Finding ids continue from the first report (H1..H2, M1..M11, L1..L12) so the two reports can be cited together.

The redesign fixed what the first report found: 23 of the 25 earlier findings are closed, and two are closed
with a small residual (M6 → L13, L3 → L32). The new findings come mostly from the redesign itself: the
teardown rehearsal, the two Terraform roots, the ruleset and the tasks that edit plan artefacts.

## What holds

- Coverage: FR-001..FR-019 each have at least one task. All 44 tasks cite an FR and carry `{tier/effort}`.
  `grep -c '^- \[ \] T'` gives 44 and the plane has 44 pending.
- File order is a workable execution order: T042 before T025 (the dependency is in the image), T041 before
  T029, T030 → T043 → T044 → T031, and T035 last in Phase 10 after the review task T040.
- The apply order platform → image → scan → app is real: `infra/platform` holds everything the index needs,
  the deploy identity has the data-plane role, and `app` lists `scan` in `needs` (T029 tests it).
- The scan job in `deploy.yml` holds no Azure credentials and scans the pushed digest.
- Memory is keyed by `(principal_id, conversation_id)` in plan.md, data-model.md, contracts/api.md, T013 and T015.
- One chunk-id formula in plan.md, data-model.md and T011.
- `.gitignore` plan, T003 and its test agree; the committed reports are named the same in every artefact.
- D-012..D-016 and ALT-021..ALT-028 on the plane match plan.md and research.md; D-011 is `superseded`.
- No `[NEEDS CLARIFICATION]`, TODO or TBD markers. Unknowns are listed as A-009..A-024 with a verifying task.
- No Owner or Contributor at subscription scope; the idle cost table exists (SC-010).

## Earlier findings: check of each claimed fix

| Earlier | Claimed fix (plan § Analysis follow-up, R-17) | Verdict |
|---|---|---|
| H1 | two roots, three-step deploy, data-plane role | **Fixed.** New gap in what the IaC assertions cover: M13 |
| H2 | scan the deployed digest; ruleset; environment | **Fixed for the scan.** The ruleset part is not designed enough: M14 |
| M1 | eval principal; owner runs the Azure eval | Fixed |
| M2 | T042 and the dependency | Fixed. T030's test omits the App Insights check: L23 |
| M3 | token flow, A-019, A-020, A-024 | Fixed (as assumptions with fallbacks) |
| M4 | `latest-<mode>` alias; committed reports; `.gitignore` | Fixed. Side effect in stage 3: L22 |
| M5 | principal + conversation key; how memory is used | Fixed. It depends on `ENV=azure`, which nothing sets or checks: M15 |
| M6 | bootstrap tags everything; `owner` value | Fixed in the plan. T027's test asks for an impossible flag: L13 |
| M7 | A-021; three flags in T025's test | Fixed |
| M8 | plan JSON never committed; all-zero fixture | Fixed. T028's grep also blocks public ids: L25 |
| M9 | A-022; visibility step in T030 | Fixed |
| M10 | `--max-p95-ms`, `check_ci.sh`, teardown rehearsal | Fixed on paper. The rehearsal's second deploy cannot run: **H3** |
| M11 | `iac` job moved to T028; T026 not `[P]` | Fixed |
| L1 | one chunk-id formula | Fixed |
| L2 | layout and target lists | Fixed. `make deploy` and `make smoke-local` are still undefined: L18, L19 |
| L3 | `check_workflows.sh` | Fixed. One other check in T004 still cannot fail: L32 |
| L4 | T005 `[P]`, T006 after it | Fixed |
| L5 | numbers or a task for each value | Fixed. The Azure threshold has no value before T044: L21 |
| L6 | SC-007 covers both workflows | Fixed |
| L7 | totals, phase count, trace model | Fixed. `status: draft` in spec.md is a stated, accepted residual (not counted) |
| L8 | stub judge | Fixed |
| L9 | `api/principal.py`, T016 | Fixed |
| L10 | owner steps, merge points | Fixed. Two marks are missing: L17 |
| L11 | gitleaks digest; `PYTHON_IMAGE` | Fixed. Other images in the release path are tag-pinned: L26 |
| L12 | one source for the snippet and the pin rule | Fixed |

## Findings

| ID | Sev | Pass | Where | Finding | Suggested fix |
|---|---|---|---|---|---|
| H3 | High | invariants | plan § Azure resources (Teardown), D-015, R-10 "State inside the spec RG", T027, T043 | **The second deploy of the teardown rehearsal cannot run as planned.** Teardown is `az group delete` only. Two resources keep their names after deletion: an Azure OpenAI account ("Once you delete a resource, you can't create another one with the same name for 48 hours. To create a resource with the same name, you need to purge the deleted resource", [recover or purge](https://learn.microsoft.com/en-us/azure/ai-services/recover-purge-resources)) and a Log Analytics workspace ("Azure reserves its name, so you can't use it to create another workspace" for 14 days, [delete workspace](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/delete-workspace)). Both names are fixed (`oai-llmlab-<sfx>` with the same `<sfx>` because the RG id is the same, and `log-llmlab`), so the `platform` apply in T043 fails. Purge with Contributor needs the role "at the subscription level" (same page), which the deploy identity must not have, so it is an owner step. D-015's claim that bootstrap and deploy are repeatable is false as designed, and neither behaviour is listed as an assumption. | Teardown purges the deleted OpenAI account and force-deletes the workspace (owner's credentials), then checks `az group exists`. Add both as assumptions verified in T006 with the exact commands. State in the README and `docs/02` that a re-deploy needs the purge. Extend T027's dry-run test and T043's steps. Amend D-015's rationale. |
| M12 | Medium | invariants | T005, T006, T011, T041; `.claude/rules/factory.md`; CLAUDE.md "Where truth lives" | **Four implementation tasks edit hashed plan artefacts.** T005 and T006 rewrite parts of `research.md` and `plan.md`, T011 adds to R-13, T041 adds to R-11. The plane records the plan-phase hashes; `stf_verify` reports such a file as "changed without stf_reopen_phase" (plugin test `factory.test.ts:233`). After T005 every later verify and every handoff Position probe is unclean, and the only sanctioned way back (`stf_reopen_phase`) clears the gate and the analyze result. | Give verification results their own file outside the hashed set (for example `specs/001-llm-landing-lab/verification.md`, written by T005, T006, T011 and T041) and keep plan.md and research.md frozen; or record each outcome as plane evidence. If a verification really changes the design, that is a deliberate reopen, and the task should say so. |
| M13 | Medium | invariants | plan § CI/CD `deploy.yml` jobs 1 and 4; § Security controls rows 1 and 2; T028, T029 | **The plan assertions run on the root that has nothing to assert.** `pytest tests/iac --plan-json` runs in job 4 on the `infra/app` plan and checks tags, `local_auth_enabled` and "no subscription-scope role". The OpenAI account and every role assignment are in `infra/platform`, which job 1 applies with no plan step and no assertion. On the real deploy the `local_auth_enabled` and role checks pass on an empty set. Only the tags check is real, and only for the two `infra/app` resources. | Job 1 does plan → `terraform show -json` → `pytest tests/iac --plan-json` → apply, as job 4 does. The assertions fail when an expected resource type is absent from the plan they are given (per-root expectations), so they cannot pass on nothing. |
| M14 | Medium | underspecification | plan § CI/CD Protection, § Security controls "Fail-closed gates"; R-11; D-013; T041, T030 | **The required checks are not designed.** The ruleset is said to require "the `ci` and `secrets` checks", but those are workflow names. A ruleset takes status check contexts ("The status check context name that must be present on the commit", [REST rules](https://docs.github.com/en/rest/repos/rules)), and each job creates its own check run. `ci.yml` has seven jobs added over three stages (`doccheck` arrives in stage 3), and the `secrets` workflow's job is `gitleaks`. R-11 defers the payload to T041 without an assumption id. A context that never reports blocks every merge; a job that is not listed is not required, which is the gap H2 was about. Also, T041's test needs the owner to have run the script, while T030's plan runs it again. | Decide in the plan: either one aggregate job in `ci.yml` (for example `ci-gate`, `needs` every other job, fails unless all succeeded) that is the single required context together with `gitleaks`, or an explicit list that `protect.sh` is re-run to extend. Add an assumption for the context naming, verified in T041. Say once when the owner runs `protect.sh` (T041 or T030, not both). |
| M15 | Medium | underspecification | plan § Azure resources (Container App row), § Conversation memory, § Agent loop; contracts/api.md; T028, T029 | **The container app's runtime settings are not listed, and one of them is security-relevant.** The row names only `APPLICATIONINSIGHTS_CONNECTION_STRING`. The app also needs `PROVIDER=azure`, `ENV=azure`, the OpenAI endpoint and the client id of `id-llmlab-app` (R-02). If `ENV=azure` is missing, the app ignores `X-MS-CLIENT-PRINCIPAL`, every caller becomes the demo principal, D-014's isolation and the leave-balance binding are silently off, and `/openapi.json` is served. Nothing in `smoke.sh` or the IaC tests checks it. How the `image` job gets the endpoint from the `platform` job is not stated either. | List the env vars in the Container App row and in T028. Add an IaC assertion that the container has `ENV=azure` and `PROVIDER=azure`, and a smoke check that `/openapi.json` returns 404 in Azure. Name the `platform` job output (or data lookup) that gives `image` the endpoint. |
| L13 | Low | inconsistency | T027 tests | "Every `az … create` line carries `--tags`" cannot hold: `az role assignment create` and `az identity federated-credential create` have no `--tags` parameter ([role assignment](https://learn.microsoft.com/en-us/cli/azure/role/assignment#az-role-assignment-create), [federated credential](https://learn.microsoft.com/en-us/cli/azure/identity/federated-credential#az-identity-federated-credential-create)), and the plan says the Entra app has no tags. A script written to pass this test fails on its first real run. | Limit the check to the taggable resources (group, storage account, identity). |
| L14 | Low | inconsistency | R-15 vs D-012, plan § Azure resources | Storage Blob Data Contributor for the deploy identity is "on the state container" in R-15 and "scoped to `rg-stf-llm-landing-lab`" in D-012. | One scope (the container is the narrower one). |
| L15 | Low | inconsistency | A-018 fallback vs plan "By" column | The fallback has bootstrap assign the OpenAI role to the app identity, but `id-llmlab-app` is created by `infra/platform`, after bootstrap. Without RBAC Administrator, `infra/platform` also cannot assign the eval principal's role. | In the fallback, bootstrap creates `id-llmlab-app` and makes all three assignments, and `infra/platform` reads the identity as data. |
| L16 | Low | inconsistency | T029, T038, T041 tests | Each has a test that only a later task can produce: "the first deploy run in T030 is green" (T029), "the run triggered by the `stage-3` tag push in T035" (T038), "after the owner runs it" (T041). The task cannot be closed with evidence when it is worked. | Keep each task's tests local; move the later proof to T030 and T035, which already carry it. |
| L17 | Low | inconsistency | T006, T041; plan § Phases "Owner steps" | T006 reads the subscription's model quota, which needs the owner's `az login`, and is not marked. T041's `owner:` is in the middle of the plan line, while the convention is "starts with `owner:`". T006 is missing from the plan's owner list. | Mark both the same way and add T006 to the list. |
| L18 | Low | underspecification | plan § Repository layout (`deploy` target), § CI/CD; T029, T043 | `make deploy` is "wired" but never defined, and `deploy.yml` triggers only on push to `main`, so there is no manual run for T043 other than re-running an old run. No `concurrency` group is given, so two merges close together run two applies against one state. | Define `make deploy` (for example `gh workflow run deploy.yml`), add `workflow_dispatch`, and add a `concurrency` group without cancel-in-progress. |
| L19 | Low | ambiguity | T017, T018, T031, T038; SC-001 | `make smoke-local` is "a scripted curl". Whether it starts the app is not said; T018, T031 and `stages.yml` run it with no server started. | Make it self-contained: start the app, wait for `/healthz`, curl, stop. |
| L20 | Low | underspecification | plan § Provider interface, § Ingest, § Evaluation; T012, T044 | Chunk ids do not depend on the embedding provider and there is one index path. After `make ingest PROVIDER=azure`, `make run` (stub ingest) finds every chunk unchanged, keeps the Azure vectors and then "fails loudly" at query time. | Ingest rebuilds the index when the stored provider id differs, or the path is per provider (`data/index/hr-<provider>.sqlite`). Add the case to T011. |
| L21 | Low | underspecification | plan § RAG; T029, T030, T044 | The Azure `RELEVANCE_THRESHOLD` is tuned in T044, after the first deploy. `smoke.sh` in T030 needs ≥ 1 citation from the deployed app before any Azure value exists. | Name the initial Azure value (a low, permissive one) and say T044 replaces it. |
| L22 | Low | inconsistency | T034; plan § Evaluation; SC-003 | T034 re-runs `MODE=rag` and overwrites the committed `latest-rag.json`. Its tests re-check neither SC-003 (hit rate ≥ 0.80) nor the rag p95, and the numbers typed into `docs/02` in T044 then differ from the report `docs/04` is generated from. | T034's test repeats the T044 check on the new report; `docs/02` says its numbers are those at tag `stage-2`. |
| L23 | Low | coverage | T030 tests; plan § Test strategy NFR-006 | The plan assigns "one request appears in App Insights" to T030; T030's plan line mentions it but its tests do not. | Add a query (for example `az monitor app-insights query`) to T030's tests. |
| L24 | Low | ambiguity | plan § CI/CD job 4, § Security controls; T029 | "No role assignment at subscription scope" does not say for whom. The owner (who is also the eval principal) necessarily has a subscription role, so an unscoped check always fails. | Scope the check to `id-llmlab-app` and `id-llmlab-deploy`. |
| L25 | Low | inconsistency | T028 tests; R-05, A-020 | The grep for any non-zero GUID under `infra/` also catches public ids: the Azure CLI client id for `allowedApplications` and any built-in role definition id. Where the CLI id lives is not said. | Use `role_definition_name`; pass the CLI client id as a variable with its doc URL, or allowlist it in the grep. |
| L26 | Low | invariants | R-06, R-12; security rule "Pin versions" | The release build pins the Python base image by digest, but `ghcr.io/astral-sh/uv:0.13.7` (copied into the builder) and the scanner images used by `make scan` are by tag. | Pin the uv image by digest in the release build and the `make scan` images by digest. |
| L27 | Low | invariants | plan § Azure resources (Container App row); NFR-001; R-15 "No Key Vault" | `APPLICATIONINSIGHTS_CONNECTION_STRING` is a plain environment variable and the plan says there are no runtime secrets. Whether the connection string counts as one is not addressed. | State the classification with a source in T006; if it counts, use a Container Apps secret reference or Entra-authenticated ingestion. |
| L28 | Low | invariants | T039 vs T030; azure rule "document a teardown command in the README"; FR-015 | The README gets the teardown and cost text in Phase 10; the first deploy is in Phase 7. `docs/02` (T044) also comes after it. | Add the teardown and idle-cost lines to the README in T027. |
| L29 | Low | underspecification | plan § Azure resources (Budget); T027 | The $10 budget alert has no recipient. An email address must not be committed to a public repo. | A bootstrap argument (`--alert-email`) or a contact role. |
| L30 | Low | inconsistency | T017; US7 | `docs/01-basic-rag.md` links `docs/04-results.md`, which does not exist until T036, so the link is dead at tags `stage-1` and `stage-2`. | Say "see the results chapter in stage 3" without a link, or add a stub `docs/04` in T017. |
| L31 | Low | ambiguity | plan § Evaluation; NFR-007, NFR-008; SC-004 | The eval calls the pipeline in process from the owner's machine, so the p95 is not the deployed API's end-to-end latency. Temperature and seed for the chat and judge calls are not stated, and SC-004 rests on about 15 multi-hop test cases. | State what the latency measures, set temperature 0 for the answer and judge calls and record it in the report header. |
| L32 | Low | ambiguity | T004 tests | `grep -c … file1 file2 file3` "shows 1 or more for each file" needs a person to read it: grep exits 0 if any file matches. | Loop over the files and fail on the first without a match. |

## Handoff watch points

| Watch point from H-003 | Outcome |
|---|---|
| Each claimed fix checked against artefacts and tasks | 23 closed, 2 closed with a Low residual (table above) |
| Two Terraform roots | Order is sound. The assertions moved with the wrong root (M13); the fallback for A-018 no longer fits (L15) |
| Four-job `deploy.yml` | `needs` chain and credentials are right. Missing: runtime env (M15), manual trigger and concurrency (L18) |
| T041..T044 placed mid-file in Phase 7 | Order is right. T041's test depends on an owner step (L16); T043's second deploy fails (H3) |
| T035 after T040 in Phase 10 | Right: the review precedes the last PR |

## Next step

Reopen **plan**. H3, M13, M14 and M15 change plan.md (§ Azure resources, § CI/CD, § Security controls) and
research.md (new assumptions, R-10, R-11, R-15); M12 changes where four tasks write. Then regenerate the
affected tasks (T004, T005, T006, T011, T017, T027..T030, T034, T038, T039, T041, T043) and run analyze again
in a fresh session. spec.md needs no change.
