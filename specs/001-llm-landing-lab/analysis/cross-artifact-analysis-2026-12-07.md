# Cross-artifact analysis 4: LLM Landing Lab

> seq: 001 · run analyze-001-20261207-1 · 2026-12-07 · fresh session (handoff H-007)
> inputs: spec.md, research.md (R-01..R-19, A-009..A-034), plan.md, data-model.md, contracts/api.md, tasks.md
> (45 tasks), verification.md (skeleton, 26 + 8 rows), `.claude/rules/*`, the existing `Makefile`, `.gitignore`,
> `.githooks/pre-commit`, `.github/workflows/secrets.yml`, plane decisions D-001..D-022 and ALT-001..ALT-035,
> the three earlier reports (28, 56 and 74 out of 100)

## Result

| | |
|---|---|
| Health score | **88 / 100** |
| Findings | 0 Critical · **0 High** · 1 Medium · 8 Low |
| Gate | **Passes** (needs ≥ 80 and 0 High) |
| Open before implementation reaches it | M18 (the tuning rule of the HR-domain gate), before T023 |

Scoring: 100 − 1×4 (Medium) − 8×1 (Low) = 88.

Finding ids continue from the earlier reports (H1..H3, M1..M17, L1..L50).

Severity rule, unchanged from report 3. High: the work cannot run as planned, or a repo rule is broken.
Medium: doing the tasks as written would likely give a wrong or insecure result, or force a design decision in
the middle of implementation. Low: a local defect with an obvious fix that needs no design decision.

All 20 findings of the third report are closed in the artefacts and tasks. The new design of this round holds
up in five of its six parts. The one Medium is in the sixth: the rule that tunes `DOMAIN_THRESHOLD` leaves no
margin, so the check that follows it fails about half the time by construction. The Lows are paths that were
not followed to the end (the eval principal, the `a014` fallback) and checks that cover less than the rule
they enforce.

## What holds

- Coverage: FR-001..FR-019 each have at least one task (counts 1 to 9). All 45 tasks cite an FR and carry a
  `{tier/effort}`. `grep -c '^- \[ \] T'` gives 45; the plane has 45 pending; `stf_verify` is clean.
- Artefact hashes on disk equal the plane's for all six files. No edit was made to plan.md after its hash was
  recorded (no lifecycle drift). No `[NEEDS CLARIFICATION]`, TODO or TBD markers.
- **Scanner exceptions (D-021).** One rule in the plan, D-021, R-19 and T004. Both files exist from T004.
  Every Trivy step carries `version:` and `trivyignores: .trivyignore` (T025, T028, T029), `ignore-unfixed:
  false` where it applies (T025, T029), and T029 has `check_workflows.sh` check the deploy step. OSV-Scanner
  reads `osv-scanner.toml` in `deps` (T026) and in `scan` (T029). `make scan` uses the same files. T040 reads
  every entry. `docs/02` states the rule (T044).
- **Fallback switch.** One committed list. T006 names the value, T027 creates the file and has bootstrap read
  it, T028 gives both roots `var.fallbacks` and the assertions `--fallback`, T029 turns the file into both
  argument forms and tests that snippet. In `a014` bootstrap makes the registry and both role assignments, so
  the deploy identity's role constraint and the platform assertion are unchanged.
- **Principal and mode.** `ENV=azure` without a valid principal is a 401 from the app in the plan, the
  contract, T013 (three cases) and T016. `mode=agentic` is 422 until T033, which replaces it and changes the
  T013 test; `stages.yml` checks each tag against its own tests, so both behaviours stay proven.
- **Freeze test.** T005 and T006 compare `sha256sum` with `.stf/export/specs.json`. Run in this session: both
  hashes are found in that file. T036 generates twice and compares, and `--check --out` is defined.
- **Local tools.** No task test calls a bare `shellcheck` or `yq`; T017, T027, T029, T041 and T004 use
  `make shellcheck`, and `check_workflows.sh` uses the yq container. `command -v` still finds neither tool
  locally, and the plan no longer needs them.
- **Planted documents.** The skip rule is in the plan, T011 (both directions), T012 (code and a query on the
  built index), T010 (`check_data.py`) and T022 (the planted folder as its own root).
- verification.md: T006's regex matches 22 rows, the ids in its title; T005 covers 3; T041 covers A-028;
  T043 adds notes to four rows whose Task column names it. 26 rows in all.
- Owner steps: the nine tasks whose plan line starts with `owner:` are the nine in the plan's list.
- No Owner or Contributor at subscription scope for an identity the project creates.

## Earlier findings: check of each claimed fix

Checked against the artefacts and tasks, not against plan.md § Analysis follow-up 3.

| Earlier | Verdict |
|---|---|
| M16 | **Fixed** |
| M17 | **Fixed** as asked (rule, per-provider setting, labelled set, check on Azure). The tuning step it added is M18; residuals L54, L58 |
| L33 | Fixed (five writers in the plan, D-022, T043 and the file's header; status stays `verified`) |
| L34 | Fixed (one `git check-ignore -q` per path) |
| L35 | Fixed (sha256 against the plane's record; T036 generates twice) |
| L36 | Fixed (five steps in order; what `--dry-run` prints; `az` removed from `PATH` in the test) |
| L37 | Fixed. The `a014` half has no test: L53 |
| L38 | Fixed |
| L39 | Fixed (full v1 base URL, asserted by regex in the platform plan; T028 tests a bare hostname fails) |
| L40 | Fixed |
| L41 | Fixed (stub starts at `0.10`, two anchor tests, T014 adjusts, T020 tunes). Side effect: L51 |
| L42 | Fixed ("Other settings" table). Side effect: L51 |
| L43 | Fixed |
| L44 | Fixed (D-022 corrects D-012) |
| L45 | Fixed |
| L46 | Fixed |
| L47 | Fixed (one `TEMPERATURE` setting in T008, T014, T020, T024, T033 and the contract) |
| L48 | Fixed (fix PRs; T030 and T043 stay open until green) |
| L49 | Fixed. What the standing check does not cover: L55, L56 |
| L50 | Fixed (T044 adds the numbers to `docs/01`; T031 ships them) |
| Not scored (3) | Now A-032, A-033, A-034, each with a fallback, in T006's list and in verification.md |

## Findings

| ID | Sev | Pass | Where | Finding | Suggested fix |
|---|---|---|---|---|---|
| M18 | Medium | underspecification | plan § Guardrails "Tuning" and "Check"; D-020; T023, T044 | **The tuning rule for `DOMAIN_THRESHOLD` has no margin, so the check after it fails about half the time by construction.** The rule is "the largest threshold at which no on-topic `dev` question is refused", which is exactly the lowest similarity among the 6 on-topic `dev` questions. The check then requires that none of the 6 on-topic `test` questions is refused. Any `test` question that scores below the lowest `dev` question is refused. With 12 questions of one kind split 6 and 6, the lowest of the 12 is in the `test` half in about one case out of two. This applies to the stub (T023, and the same check is a test in CI) and to Azure (T044). Two more gaps sit on the same step. "If no Azure threshold passes" implies trying other values against the `test` half, which the rule does not allow and which would be tuning on the test data. And the stub has no stop rule at all: if the hashed bag-of-words vectors cannot meet the three limits, T023 has no way to finish except by changing the set or the limits on its own. | Tune with a margin that is stated in the plan (for example the midpoint between the highest off-topic and the lowest on-topic `dev` similarity, or the lowest on-topic `dev` value minus a fixed margin). Say that the `test` half is run once per provider. Give the stub the same stop rule as Azure, or say which limits the stub must meet. |
| L51 | Low | inconsistency | T008 tests; plan "Other settings"; T014, T020, T023, T044 | T008 adds a test that every setting has "the listed default" of the plan's two tables. Four later tasks change those defaults in `config.py` (T014 may move the stub relevance value, T020 and T023 tune the stub values, T044 replaces the Azure `0.0` and `-1.0`), and none says the test changes with them. The table also lists no starting value for the stub `DOMAIN_THRESHOLD`; only T008 says `-1.0`. | The test checks names and types, and values only for the settings that are never tuned; or each tuning task updates it. Put the stub's `-1.0` in the table. |
| L52 | Low | coverage | R-15; plan Bootstrap; T027, T029, T030, T043, T044 | **The eval principal is not carried to the tasks.** T044 and T034 need the owner's identity to hold Cognitive Services OpenAI User (keys are off). That happens only if bootstrap gets `--eval-principal`, the secret `EVAL_PRINCIPAL_OBJECT_ID` is set, and `deploy.yml` passes it to `infra/platform`. T027's flag list names the flag for the `a018` case only; the bootstrap commands in T030 and T043 do not carry it; T029 does not say which secrets become Terraform variables (this one, and `API_APP_CLIENT_ID` for the auth config). As written, `make ingest PROVIDER=azure` in T044 is refused. | Add `--eval-principal <object id>` to the commands in T030 and T043 and to T027's flag list; in T029, name the two secrets and the variables they feed. |
| L53 | Low | coverage | T027, T028, T029 tests; plan "Fallback switch" | The `a014` path has no test. T027's dry run and T028's fixtures exercise `a018` only; nothing checks that bootstrap prints the registry and the AcrPull and AcrPush assignments, that the platform assertion drops `id-llmlab-app` as a required resource, or that the app image reference is the registry's. T027's test also uses "a temp copy of the fallback file", and bootstrap's usage line has no option that points it at another file. | One dry-run case and one fixture case for `a014`; an option or environment variable for the file path. |
| L54 | Low | inconsistency | data-model.md § DomainReport; plan § Guardrails "Check"; D-020 | D-020 and R-19 ask that at least half of the off-topic questions are "refused by the gate". The report's `refused` count is "the gate or another guardrail refused", and a case carries no refusal code, so `--min-off-topic-refused` can be met by the injection detector. | Add `refusal_code` to each case and count `off_topic` only. |
| L55 | Low | invariants | T004 (`check_workflows.sh`); plan § Security controls "Supply chain", "Scanner exceptions" | The standing check is narrower than the rules it stands for. Digests: it checks `docker run` images in the `Makefile` only; the gitleaks image in `secrets.yml` and in `.githooks/pre-commit` is checked once, by a grep in T004's test. Exceptions: it looks for `ignore-unfixed: true` in workflows and an `ignored:` list in `.hadolint.yaml`, and not for the other ways to the same effect (the hadolint action's `ignore` input, `--ignore-unfixed` or `--ignore` in the `make scan` commands). | Extend the digest check to `docker run` lines in workflows and the hook, and the exception check to those inputs and flags. |
| L56 | Low | coverage | T004 tests | The tests exercise three of the six exception rules, all on `.trivyignore`. An `osv-scanner.toml` entry without `effectiveUntil` or `reason`, `ignore-unfixed: true` in a workflow and an `ignored:` list in `.hadolint.yaml` have no failing case. | One failing temp case for each. |
| L57 | Low | ambiguity | plan "Runtime settings", § CI/CD job 2; R-02; T024, T029 | `AZURE_CLIENT_ID` is two things: the GitHub secret with the deploy identity's client id, and the app setting that selects `ManagedIdentityCredential` for `id-llmlab-app`. The `image` job runs `hrbot ingest` on a runner after `azure/login`, where only the CLI credential works. Nothing says the job must leave that variable unset; a job-level `env` with the secret, a common pattern, would make the ingest ask for a managed identity that does not exist there. | Say in T029 that the `image` job does not export `AZURE_CLIENT_ID`, or select the credential by `ENV=azure` instead of by that variable. |
| L58 | Low | ambiguity | plan § Guardrails, § RAG; T022, T023 | What the gate sees on a follow-up turn is not stated. Retrieval appends the previous user question, and the gate uses "the embedding retrieval uses", so the similarity is presumably on the combined text while the keyword check is on the new question alone. A short follow-up ("And for part-time staff?") is the case most likely to miss both signals once the threshold is tuned, and neither the domain set nor T022 has a multi-turn case. | State that both signals use the same text as retrieval, and add one follow-up case to T022. |

## Not scored: facts to confirm in T006

These come from memory, not from a page read in this session, so they are not findings.

- The shape of `X-MS-CLIENT-PRINCIPAL` for an app-only token. The app returns 401 when the header "carries no
  object id". The deploy smoke check calls with an app-only token of `id-llmlab-deploy` (A-019). If that
  header names the caller differently from a user token, the authenticated smoke step fails on the first
  deploy. Read it with A-012 and A-019.
- Whether a Container Apps environment creates a second, managed resource group. A-023 covers companion
  resources inside the spec's group only; SC-009 and the tag check look at that group only.

## Handoff watch points

| Watch point from H-007 | Outcome |
|---|---|
| HR-domain gate: rule, per-provider threshold, set, `hrbot domain-check`, three limits, T045, T022, T023, T044 | All of it is carried by the four tasks and the stub check is in the test suite. The tuning rule leaves no margin (M18); "refused by the gate" is not what the report counts (L54); follow-up turns (L58) |
| Scanner exceptions, 90-day rule, `check_workflows.sh`, `version:` on every Trivy step | Consistent in the plan, D-021, R-19 and T004, T025, T026, T028, T029, T040. The standing check and its tests cover part of the rule (L55, L56) |
| Fallback switch: bootstrap, both roots, `--fallback`, T027, T028, T029 | Wired end to end. `a014` is untested (L53) |
| `ENV=azure` → 401; `mode=agentic` → 422 until T033 | Sound in the plan, the contract, T013, T016, T033 |
| Freeze test against `.stf/export/specs.json`; T036 twice | Sound; the grep was run here and finds both hashes |
| `make shellcheck` and the yq container; no bare `shellcheck` | Sound |
| No edit to plan.md after its hash | Confirmed: disk hashes equal the plane's |

## Next step

The gate passes, so the spec moves to `done` and implementation may start with T001.

M18 is in plan.md § Guardrails, which is frozen. It does not block Phases 1 to 5. It should be settled before
T023 (Phase 6): either reopen the plan phase for that one paragraph, or record the margin as a decision that
T023 and T044 follow. L51 to L58 are wording in tasks (T004, T008, T027, T028, T029, T030, T043) and two lines
of the data model and plan; they can ride on the same change.
