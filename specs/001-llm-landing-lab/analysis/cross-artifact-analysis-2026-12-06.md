# Cross-artifact analysis 3: LLM Landing Lab

> seq: 001 · run analyze-001-20261206-1 · 2026-12-06 · fresh session (handoff H-005)
> inputs: spec.md, research.md (R-01..R-18, A-009..A-031), plan.md, data-model.md, contracts/api.md, tasks.md
> (44 tasks), verification.md (skeleton), `.claude/rules/*`, the existing `Makefile`, `.gitignore`,
> `.githooks/pre-commit`, `.github/workflows/secrets.yml`, plane decisions D-001..D-019 and ALT-001..ALT-031,
> the two earlier reports (28/100 and 56/100)

## Result

| | |
|---|---|
| Health score | **74 / 100** |
| Findings | 0 Critical · **0 High** · 2 Medium · 18 Low |
| Gate | **Fails** (needs ≥ 80 and 0 High) |
| Earliest phase at fault | **plan** (spec.md needs no change) |

Scoring: 100 − 2×4 (Medium) − 18×1 (Low) = 74.

Finding ids continue from the earlier reports (H1..H3, M1..M15, L1..L32).

Severity rule used here. High: the work cannot run as planned, or a repo rule is broken. Medium: doing the
tasks as written would likely give a wrong or insecure result, or force a design decision in the middle of
implementation. Low: a local defect with an obvious fix that needs no design decision.

All 25 findings of the second report are closed. The new design (teardown with purge, `ci-gate`, per-root
plan assertions, runtime settings, verification.md, per-provider index) holds up: none of it produced a High
or a Medium. The two Mediums are older gaps in the guardrail design that the first two passes did not reach.
Most Lows are test commands that cannot do what they say, and fallback paths that were not followed to the end.

## What holds

- Coverage: FR-001..FR-019 each have at least one task (counts 1 to 9). All 44 tasks cite an FR and carry a
  `{tier/effort}`. `grep -c '^- \[ \] T'` gives 44; the plane has 44 pending; `stf_verify` is clean.
- Artefact hashes on disk equal the plane's for spec.md, plan.md, research.md, data-model.md, contracts/api.md
  and tasks.md. verification.md is not in the hashed set.
- No `[NEEDS CLARIFICATION]`, TODO or TBD markers.
- **Teardown.** One order in plan.md, R-10, R-18, D-017 and T027: workspace `delete --force`, account delete
  and purge, group delete, app registration delete, two checks. Both name-releasing steps run while the group
  exists, as the cited pages require. State goes with the group, so nothing drifts. The second bootstrap gets
  a new deploy identity and a new app registration, and T043 replaces the secrets. A-025..A-027 are in
  verification.md, in T006's id list and regex, and each has a fallback or a stated consequence.
- **`ci-gate`.** T004 creates it with `needs`, `if: always()` and the result check; T021, T025, T026, T028
  and T037 each add their job to `needs`; `check_workflows.sh` fails on a job that is missing, and T004 tests
  that. The two contexts (`ci-gate`, `gitleaks`) both report on every PR. A-028 can be verified in T041,
  because `main` already carries `ci.yml` after the stage 1 merge. `protect.sh` is written in T041, dry-run
  tested there, and run once in T030.
- **Plan assertions.** Both deploy jobs do plan → `show -json` → `pytest tests/iac --root …` → apply. Each
  root has a "must contain" list, and T028 tests that a fixture with a type removed fails. The unknown-scope
  case is described (configuration reference).
- **Runtime settings.** Seven variables in plan.md and "seven" in T028. `ENV` and `PROVIDER` are asserted in
  the app plan (T028 tests `ENV=local` fails), reported by `/healthz` (contract, T016 test) and checked by
  `smoke.sh` together with `/openapi.json` → 404 (T016 test, T029).
- **verification.md.** 23 assumption rows (A-009..A-031) and 8 value rows, each with the task that fills it.
  T006's regex matches exactly the ids in its title. The row greps of T005, T006, T011 and T041 match the
  skeleton's rows.
- **Per-provider index.** `data/index/hr-<provider>.sqlite` is the same in plan.md (§ Provider interface,
  § Ingest), R-03, data-model.md, T003 (`.gitignore`), T008 (`INDEX_PATH`), T011 (test), T012 and T025
  (the whole directory is copied into the image).
- Owner steps: every task that needs the owner starts its plan line with `owner:` and is in the plan's list.
- D-011 and D-015 are `superseded`; D-018 corrects D-012 and D-013; ALT-029..ALT-031 are `rejected`.
- No Owner or Contributor at subscription scope for an identity the project creates. The purge permission is
  the owner's own.

## Earlier findings: check of each claimed fix

Checked against the artefacts and tasks, not against plan.md § Analysis follow-up 2.

| Earlier | Verdict |
|---|---|
| H3 | **Fixed.** Residuals: L33, L36 |
| M12 | **Fixed.** Residuals: L33 (a fifth writer), L35 (the freeze test) |
| M13 | **Fixed.** Residual in the fallback path: L37 |
| M14 | **Fixed** |
| M15 | **Fixed.** Residuals: L39, L40 |
| L13 | Fixed (T027 checks the three taggable creates) |
| L14 | Fixed in R-15, the plan table, T027 and D-018 |
| L15 | Fixed in the text. Its wiring is L37 |
| L16 | Fixed (T029, T038 and T041 tests are local) |
| L17 | Fixed |
| L18 | Fixed (`make deploy`, `workflow_dispatch`, `concurrency`; T029 tests all three) |
| L19 | Fixed (`scripts/smoke_local.sh`) |
| L20 | Fixed |
| L21 | Fixed for Azure. The same gap exists for the stub: L41 |
| L22 | Fixed |
| L23 | Fixed |
| L24 | Fixed |
| L25 | Fixed |
| L26 | Fixed. One pin is still only said once: L45 |
| L27 | Fixed (A-029 with a fallback) |
| L28 | Fixed |
| L29 | Fixed |
| L30 | Fixed |
| L31 | Fixed. One question left: L47 |
| L32 | Fixed in T004. The same kind of defect is in T003: L34 |

## Findings

| ID | Sev | Pass | Where | Finding | Suggested fix |
|---|---|---|---|---|---|
| M16 | Medium | coverage | plan § Repository layout (`data/corpus/` row); T010, T011, T012, T017 | **Nothing keeps the planted injection documents out of the default index.** The plan says `data/corpus/_planted/` is "excluded from the default index". T010 puts at least 10 attack documents there. T012 implements `hrbot ingest data/corpus` and says nothing about skipping the folder; T011 has no test for it; `check_data.py` does not look. A task worker gets the task text, not the layout table. If the folder is walked, the attack documents are in the index at tag `stage-1` (no guardrails yet), in the stub baseline, in the Azure eval and in the deployed image. | T011: a test that an ingest of `data/corpus` yields no chunk whose document id starts with `_planted/`. T012: skip directories whose name starts with `_`. Say the rule once in plan § Ingest. |
| M17 | Medium | underspecification | plan § Guardrails (`domain.py`); T008, T022, T023, T044; FR-010 | **The HR-domain gate has no rule and no value for Azure.** The gate is "keyword + embedding similarity to the corpus centroid". Whether a question needs both or either is not said. The similarity cut-off has no setting and no per-provider default, unlike `RELEVANCE_THRESHOLD`. It is tested on the stub only (T022), whose vectors are 256-dimension hashed bag-of-words. T044 tunes only the relevance threshold, and the `dev` cases are all on-topic, so they cannot tune a gate that must refuse. In Azure the gate therefore either refuses valid questions (which surfaces as a failed SC-003 in T044) or never fires (FR-010's "restrict answers to the HR domain" is then unmet in the deployed app), and no check says which. | State the rule (for example: refuse only when there is no HR keyword and the similarity is below `DOMAIN_THRESHOLD`). Make the threshold a per-provider setting. Add a few off-topic cases that run against Azure in T044, and have `check_eval.py` fail when an on-topic `test` case is refused. |
| L33 | Low | inconsistency | T043; D-019; plan header and § Repository layout; verification.md header | T043 also writes to verification.md ("mark A-025, A-026 and A-027 as proven"). D-019, the plan and the file's own header name four writers (T005, T006, T011, T041). "proven" is not one of the file's four statuses, and the Task column for those rows says T006 only. | Name T043 as a writer. Either add `proven` to the legend or use `verified` with T043's evidence in the Note column. |
| L34 | Low | ambiguity | T003 tests | `git check-ignore -q data/index/hr-stub.sqlite eval/reports/x.json plan.json` cannot pass. Run in a scratch repo in this session: `fatal: --quiet is only valid with a single pathname`, exit 128. Without `-q` the command exits 0 when any one path is ignored, which is the defect L32 described for T004. | Loop over the three paths, one `git check-ignore -q` each. |
| L35 | Low | ambiguity | T005, T006 tests; T036 test | `git diff --quiet -- …/plan.md …/research.md` cannot fail while `specs/` is untracked (it is untracked now; reproduced: exit 0 on an untracked, changed file), and it is clean again after any commit. It does not prove that the frozen files are unchanged. T036's `git diff --exit-code docs/04-results.md` is empty in the same way on the run that first creates the file. | Compare `sha256sum` with the plane's recorded hash, or use `stf_verify {seq: 1, apply: false}` reporting no lifecycle drift. T036: generate twice and compare, or `git add -N` first. |
| L36 | Low | underspecification | T027 tests; plan § Azure resources "Teardown" | The dry-run test lists three of the five steps: `az cognitiveservices account delete` and the app registration delete are not in the expected order. The script must read the account name from Azure and skip what is already gone, and the test does not say what a dry run prints for those when there is no login and no resource group (the state at T027). | List all five steps in the expected order. Say that `--dry-run` makes no Azure call and prints `oai-llmlab-<sfx>` as a placeholder. |
| L37 | Low | inconsistency | plan § CI/CD "Plan assertions", § Azure resources "A-018 fallback"; T028, T029 | In the fallback `infra/platform` reads `id-llmlab-app` as data, but the platform "must contain" list still requires it as a resource; `--expect-role-assignments no` relaxes only the role count. T029 writes `pytest tests/iac --root platform --plan-json plan.json` and does not say how `deploy.yml` passes `manage_identity = false` and the flag when verification.md marks A-018 failed. | One switch for the fallback (for example `--identity-mode data`) that relaxes both, and a line in T029 that sets the variable and the flag from the A-018 result. |
| L38 | Low | inconsistency | research A-014 fallback; R-15; plan "Plan assertions" (platform row); D-008 | The A-014 fallback is ACR Basic with AcrPull for `id-llmlab-app`. The deploy identity may assign only Cognitive Services OpenAI User (A-018 constraint), and the platform assertion requires every role assignment to be that role. The fallback cannot be applied as written. | Say in the fallback that bootstrap creates the registry and the AcrPull assignment, or that the constraint and the assertion list both roles. |
| L39 | Low | ambiguity | plan § CI/CD job 1 and § Azure resources (Runtime settings) | The Terraform output `openai_endpoint` is called "a hostname", and the `image` job uses it as `AZURE_OPENAI_ENDPOINT`, which the same table and `.env.example` define as the full `https://…/openai/v1/` URL. An output that is the account endpoint or a bare hostname breaks the ingest. | Say the output is the full v1 base URL, and assert its suffix in T028. |
| L40 | Low | invariants | plan § Repository layout (`api/principal.py`), § Agent loop; contracts/api.md; T013, T016 | With `ENV=azure`, what the app does when `X-MS-CLIENT-PRINCIPAL` is missing or cannot be parsed is not stated. "Otherwise returns the demo principal" reads as the non-Azure case, but an implementation that falls back to the demo principal in Azure would share one conversation store and one employee among callers. The security rule is that gates fail closed. | State it: `ENV=azure` and no valid principal → 401 from the app. Add the case to T013 and the 401 line of the contract. |
| L41 | Low | underspecification | plan § RAG; T008, T013, T017, T020 | The stub `RELEVANCE_THRESHOLD` is tuned in T020 (stage 2). T008 names the initial Azure value (`0.0`) and none for the stub, yet FR-004's "I don't know" path and the stage 1 smoke check (≥ 1 citation) depend on it at tag `stage-1`. This is L21 for the other provider. | Name the initial stub value in the plan and T008, and say T020 replaces it. |
| L42 | Low | inconsistency | plan § Repository layout (`config.py` row) vs "Runtime settings" | The row says the settings and their variables are listed under "Runtime settings". That table lists what the container app sets. `INDEX_PATH`, `RELEVANCE_THRESHOLD`, `MEMORY_MAX_TURNS`, `AGENT_MAX_STEPS`, `DEMO_PRINCIPAL_ID` and `DEMO_EMPLOYEE_ID` are settings too and are not in it. | A second short table of the other settings with their defaults, or change the row's wording. |
| L43 | Low | underspecification | contracts/api.md (`mode`); T013, T016, T033 | The contract accepts `mode: agentic` from stage 1, but the agent arrives in T033. What `stage-1` and `stage-2` return for it is not said, and T013 tests "the contract". | Say that `agentic` is rejected with 422 until stage 3, and test it in T013. |
| L44 | Low | inconsistency | plane D-012 vs D-017 | D-012 (accepted) still says "teardown is one az group delete". D-017 supersedes only D-015, and D-018 corrects D-012 only for the storage role scope. | A corrects link from D-017's successor or a new decision to D-012 for the teardown clause. |
| L45 | Low | invariants | T025, T028, T029; D-010; R-12; security rule "Pin versions" | "Trivy version set explicitly, never `latest`" is carried into T025 only. T028 (Trivy config in the `iac` job) and T029 (Trivy on the deployed digest) do not say it, and `check_workflows.sh` does not check it. | Add the version to both tasks, and have `check_workflows.sh` fail on a Trivy step without a version input. |
| L46 | Low | coverage | Phase 1; tests of T017, T027, T029, T041 | Four tasks test with `shellcheck`, and T029 may use `yq`. On this machine `command -v` finds neither (uv, gh, az, docker, jq and terraform are present). T001 installs Terraform only; no Setup task installs or checks the other tools. | A check in T002 or T003 (for example `make doctor`), or run shellcheck from a container pinned by digest as `make scan` does. |
| L47 | Low | ambiguity | plan § Evaluation "Sampling"; T020, T024, T033 | The eval passes `temperature = 0`. Whether `/v1/ask` uses 0 as well is not said, so the reports may measure a configuration that the deployed app does not run. T033 does not mention the planner's temperature. | State one value for both paths (a setting, default 0), and name it in T033. |
| L48 | Low | underspecification | plan § CI/CD "Merge points"; D-016; T030 | The first deploy can only run after the stage 2 merge (the environment accepts `main` only), and the ruleset is on by then. The only failure path described is re-running `app` after the GHCR change. A red `platform`, `scan` or smoke step needs a fix PR that the merge-point table does not have. | Say that fixes go through `fix/<slug>` PRs with the same two checks, and that T030 stays open until a deploy is green. |
| L49 | Low | underspecification | plan § Security controls "Fail-closed gates"; R-12; T025, T028, T029, T040 | The scanners fail on HIGH and CRITICAL, and nothing says how a finding without a fix or a deliberate setting (the public ingress of D-003, public network on the OpenAI account) is handled. Without a rule, the first such finding is settled by whoever works the task, in a gate the portfolio is about. | One rule: exceptions live in a committed ignore file, each with a reason and a review date, and `check_workflows.sh` or T040 checks the file. Say whether unfixed findings are ignored. |
| L50 | Low | coverage | FR-017; T017, T044, T036 | FR-017 asks each stage chapter for "that stage's eval numbers". `docs/01-basic-rag.md` says the numbers arrive later, and no later task adds the basic RAG numbers to it. | T044 or T036 adds the rag numbers to `docs/01` (labelled with the tag they were measured at), or the plan says why the pointer is enough. |

## Not scored: facts to confirm in T006

These come from memory, not from a page read in this session, so they are not findings. Each could break the
first deploy or the rehearsal if true.

- A token for `api://<app client id>` may need a service principal for the `llmlab-api` app in the tenant.
  The bootstrap list names the app registration only. Check with the A-019 and A-020 reading.
- `az consumption budget create` may not take notification recipients. `--alert-email` may need `az rest`.
- Deleting an Azure OpenAI account that still has deployments and a custom RAI policy may need them deleted
  first. T043 would show it; the purge page reading in T006 can settle it earlier.

## Handoff watch points

| Watch point from H-005 | Outcome |
|---|---|
| Teardown order, A-025..A-027, T027's dry run, T043 | Order and assumptions are sound. T027's test covers three of five steps (L36). T043 writes to verification.md (L33) |
| `ci-gate`, the `needs` additions, `protect.sh`, A-028 | Sound. All five later jobs are added. One run of `protect.sh`, in T030 |
| Per-root assertions, unknown scope, A-018 fallback | Normal path sound. The fallback is not wired through (L37) |
| Runtime settings, `/healthz` `env`, smoke checks | Consistent across plan, contract, T016, T028, T029. Output form (L39); missing principal (L40) |
| verification.md as the only place four tasks write; grep tests | Row greps match. A fifth writer (L33). The freeze test is empty (L35) |
| Per-provider index path | Consistent in all seven places |

## Next step

Reopen **plan**. M17 changes plan.md § Guardrails and the settings; L39 to L43, L47 to L49 and the fallback
texts (L37, L38) are plan or contract wording. M16 and L33 to L36, L45, L46, L50 change tasks (T003, T005,
T006, T011, T012, T013, T027, T028, T029, T036 or T044, T043). L44 is one plane decision. spec.md needs no
change. Then run analyze again in a fresh session.
