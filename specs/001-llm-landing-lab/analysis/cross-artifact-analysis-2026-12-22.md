# Cross-artifact analysis 5: LLM Landing Lab

> seq: 001 · run analyze-001-20261222-1 · 2026-12-22 · fresh session (handoff H-021)
> inputs: spec.md, plan.md, research.md (R-01..R-20, A-009..A-034), tasks.md (45 tasks, 36 done),
> verification.md (the A-022 and A-023 rows), `.claude/rules/*`, plane decisions D-023..D-026, the report of
> 2026-12-07 (88 out of 100), and the code on `main` at f313a04 for the four D-026 points
> (`scripts/bootstrap.sh`, `scripts/smoke.sh`, `scripts/tag_generated.sh`, `infra/`, `tests/iac/`,
> `.github/workflows/deploy.yml`, `README.md`, `docs/02-hardening.md`)

## Result

| | |
|---|---|
| Health score | **95 / 100** |
| Findings | 0 Critical · **0 High** · 0 Medium · 5 Low |
| Gate | **Passes** (needs ≥ 80 and 0 High) |
| Open before implementation reaches it | L61, when T039 is worked |

Scoring: 100 − 5×1 (Low) = 95.

Finding ids continue from the earlier reports (H1..H3, M1..M18, L1..L58).

Severity rule, unchanged. High: the work cannot run as planned, or a repo rule is broken. Medium: doing the
tasks as written would likely give a wrong or insecure result, or force a design decision in the middle of
implementation. Low: a local defect with an obvious fix that needs no design decision.

Scope. This run follows the plan reopen of 2026-12-21 (D-026). It checks the four corrections across plan.md,
research.md, tasks.md and the code on `main`, and runs the six passes over the nine pending tasks (Phases 8 to
10). The 36 done tasks were not re-analysed as work to do; their text was read only for statements that now
contradict the plan. L51 to L58 of the last report concern done tasks and were not checked again.

## What holds

- **Five tags.** plan § Azure resources (intro, Bootstrap, both plan-assertion rows, deploy job 4, SC-008 row),
  R-20 and D-026 agree. The code agrees: `scripts/bootstrap.sh` builds five `--tags` and takes
  `--product-line` and `--environment`; both Terraform roots have the two variables and put them in
  `local.tags`; `tests/iac/test_plan.py` is parametrised over the five; `scripts/smoke.sh` and
  `scripts/tag_generated.sh` query all five; `README.md` and `docs/02-hardening.md` name the five.
  `grep -c 'three tags' plan.md` prints 0.
- **Immutable subject.** The same form in the plan's identity row, the Bootstrap paragraph, R-11 (revised),
  R-20, D-026 and `scripts/bootstrap.sh` (ids read from the GitHub API; placeholders in `--dry-run`). No id is
  committed.
- **Generated alert rule.** The plan's resource row, the note after deploy job 4, R-20, the A-023 row and
  `deploy.yml` agree: `tag_generated.sh` runs after the apply in `platform` (line 79) and in `app` (line 260),
  before the smoke check. `infra/platform/versions.tf` says why the rule is not disabled. The scope rule of
  R-15 is kept: no role outside the resource group.
- **GHCR visibility as a remedy.** The plan (Bootstrap, CI/CD note, Owner steps, M9 row), R-06 (revised), R-20
  and the text `bootstrap.sh` prints agree. R-20 labels the cause as an open Assumption, not a fact.
- **spec.md.** FR-013 and SC-008 name `project`, `spec` and `owner`. Five tags satisfy both. Not a finding.
- Coverage: FR-001..FR-019 each have at least one task (counts 1 to 9). All 45 tasks cite an FR and carry a
  `{tier/effort}`. 36 `[X]` and 9 `[ ]` markers, the same as the plane.
- Hashes: spec.md, plan.md and research.md on disk equal the plane's record. tasks.md equals it once the `[X]`
  markers are read as `[ ]`. `stf_verify` reports no lifecycle drift, no marker mismatch and no open run.
- No `[NEEDS CLARIFICATION]`, TODO or TBD marker. No open question in the plane.
- Rules: no Owner or Contributor at subscription scope; OIDC only; all 16 dated `.trivyignore` entries expire
  2027-03-01, which is inside the 90-day limit.
- The pending tasks keep the order tests → implementation → eval → docs, and each names its test command.
  Tags `stage-1` and `stage-2` exist; `stage-2` is on d4910d2.

## Handoff probes

| Claim in H-021 | Outcome |
|---|---|
| Phase is `analyze`, gate set by run lifecycle-001-20261221-1 | Confirmed (`stf_get_spec 1`) |
| D-026 and R-20 are in plan.md and research.md; no "three tags" in the plan | Confirmed |
| spec.md unchanged; tasks.md content unchanged | Confirmed by hash |
| 36 done, 9 pending; no open run | Confirmed (`stf_status`, `stf_verify`) |
| The work was on local branch `chore/stf-t031` | It is merged: PR #8, and PR #9 after it. `main` equals `origin/main` |
| 15 `.trivyignore` entries | 16 now (PR #9 added one for glibc) |

## Findings

| ID | Sev | Pass | Where | Finding | Suggested fix |
|---|---|---|---|---|---|
| L59 | Low | inconsistency | plan § Guardrails "Tuning", header decision list; D-023 | The reopen folded D-026 into the plan and left D-023 out. The plan still gives the old tuning rule ("the largest threshold at which no on-topic `dev` question is refused"), which D-023 replaced with the midpoint rule that T023 and T044 applied. The header's decision list stops at D-022 and then names D-026. A reader of the plan gets a rule the code does not follow. | At the next plan reopen, replace the sentence with the D-023 rule and add D-023 to the header. Until then D-023 is the record. |
| L60 | Low | inconsistency | plan § Azure resources "Bootstrap" usage line; § Repository layout scripts row | The usage line lists `--owner`, `--no-budget`, `--eval-principal` and `--dry-run`, and not `--product-line` and `--environment`, which the paragraph above it names. The scripts row lists seven shell scripts and not `tag_generated.sh` (D-026) or `fallback_args.sh` (T029), both on `main`. | Add the two flags and the two scripts at the next plan reopen. |
| L61 | Low | inconsistency | tasks.md T039 (pending); T027, T030 (done); plan § Phases "Owner steps" | T039 lists "GHCR visibility" among the deploy prerequisites the README must give. D-026 makes it a remedy, not a prerequisite. Worked as written, T039 puts a step in the README that the plan removed. The done tasks T027 and T030 also carry the old text (three tags; the owner makes the package public; T030's tag query checks three tags); that is history and changes nothing. | When T039 is worked, write the visibility change as a remedy, as the plan and `bootstrap.sh` do, and say so in the task outcome. No task re-import is needed. |
| L62 | Low | underspecification | R-20 "Generated alert rule"; plan alert-rule row; SC-008; T039, T035 | R-20 states a limit: Azure creates the rule some minutes after Application Insights, so after a deploy onto an empty group the rule is untagged until the next deploy, and the smoke check passes because it does not see the rule yet. SC-008 is then false for that time. The plan row and `docs/02` do not state the limit, and no pending task tells a reader who starts from an empty group to run `make deploy` a second time. | State the limit and the second `make deploy` in the README deploy section (T039). T035's deploy is onto an existing group, so its smoke check does see the rule. |
| L63 | Low | coverage | R-20 "GHCR package visibility"; A-022 rows in research.md and verification.md; T040 | Why the package was public is an open Assumption, and no task owns it. verification.md still shows A-022 as `verified` with no note of the contrary observation. research.md says the assumption rows "are not edited", and the A-023 row was edited for R-20 while the A-022 row was not. | T040 (the security review) reads the package's visibility and how it was set, and records the result in its outcome. A `T040:` note on the A-022 row would follow the pattern T043 used. |

## Not scored

- spec.md still says `status: draft` in its header (L7 of the first report: left as is so the recorded hash
  does not change).
- T034 needs the owner's identity to hold Cognitive Services OpenAI User on the account (L52 of the last
  report). Whether the current deployment has that assignment was not read in this session; T044 ran the
  same commands on 2026-12-20 or before, so it held then.
- Known gaps named by the handoff and already owned by a task: `scripts/doccheck.py` does not exist yet
  (T037; `make doccheck` prints "not yet"), and the `.trivyignore` reasons need the owner's review (T040).

## Next step

The gate passes, so the spec moves to `done` and implementation may resume with T032 (sonnet/high), the first
task of Phase 8, on a new branch `feat/001-llm-landing-lab-phase8` cut from an up-to-date `main`.

L59 and L60 are wording in the frozen plan and can wait for the next reopen. L61 and L62 are settled inside
T039, and L63 inside T040; none needs a design decision.
