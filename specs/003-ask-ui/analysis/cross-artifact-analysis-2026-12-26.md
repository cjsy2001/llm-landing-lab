# Cross-artifact analysis: spec 003 ask-ui

> 2026-12-26 · run `analyze-003-20261226-1` · fresh session (handoff H-033) · read-only on spec.md,
> research.md, plan.md and tasks.md · `main` at 90dea16 (PR #17 merged; the H-033 line "not pushed" is
> stale) · artefact hashes match the plane · `stf_verify` clean

## Result

**Fails the gate.** Health score **72** (the gate needs 80 or more), with **0 High** findings.

| Severity | Count | Points |
|---|---|---|
| Critical | 0 | 0 |
| High | 0 | 0 |
| Medium | 5 | −20 |
| Low | 8 | −8 |
| **Score** | | **72** |

Coverage is complete: each of FR-001 to FR-016, NFR-001 to NFR-007 and SC-001 to SC-010 has at least
one task, and each of the 25 tasks names a requirement or criterion. The grammar is sound (25 tasks,
nine phases, every task tiered, tests before implementation in each phase). The rules of
`.claude/rules/` hold in the plan: no secret or id in git, no new Azure resource or role, pinned
actions, the new job behind `ci-gate` with no `continue-on-error`, the idle-month cost stated.

The score falls on five disagreements that an implementer would have to settle alone. Three are about
the order of owner steps and merges, one is a security control that does less than research.md says,
and one is a requirement without a sure check. The earliest artefact at fault is spec.md (F-05, F-08,
F-09), so the spec is reopened at `specify`.

## Findings

| ID | Sev | Pass | Where | Finding | Fix |
|---|---|---|---|---|---|
| F-01 | Medium | 6 inconsistency | plan § CI/CD "Order on Azure", plan § Phases (last paragraph, item 1); research R-08; tasks header, T014 | Two orders for the owner's bootstrap step. plan.md and research.md: the owner runs `scripts/bootstrap.sh` first, then the pull request with the auth change is merged. tasks.md: the pull request with T001 to T013 is merged and deployed, then T014 runs the bootstrap step. The orders fail differently: bootstrap first means a wrong A-103 breaks the merge's own smoke check; merge first means the deployed page redirects to a sign-in that Entra ID refuses until the bootstrap runs. The merge sets differ as well: plan says phases 1 to 3 and 5 to 7 can merge first, tasks says T001 to T013 (which holds most of phase 4), then Phases 5 to 9. plan names one branch, `feat/003-ask-ui-page`, for two pull requests. | Pick one order with the owner, state why, and make plan § CI/CD, plan § Phases, R-08, the tasks header and T014 say the same. Name the second branch. |
| F-02 | Medium | 6 inconsistency | tasks header; T024 (Phase 8); T025 (Phase 9) | T024 runs "after the pull request with Phases 5 to 9 is merged and deployed", but T024 is in Phase 8 and T025 (Phase 9) is in that same pull request and reviews "the diff against main" after T024 in file order. The record T024 writes to `verification.md` after the merge has no pull request to travel in, and `main` takes no direct commit. T025's check that every assumption has an outcome cannot be in the pull request it gates. | Move the owner's check after the review (its own last phase, or the last task of Polish) and name the small pull request that carries the post-deploy records; or split T025 into a pre-merge review and a post-deploy close. |
| F-03 | Medium | 4 invariants (security) | research R-05 decision 2; plan § Components (`app.py`), § Security controls; D-045; T004, T005 | The cross-site control refuses `Sec-Fetch-Site: cross-site` only. T004 pins `same-origin`, `none` and no header as allowed and says nothing about `same-site`. The default host of a container app is under `azurecontainerapps.io`, which is not in the public suffix list (checked 2026-12-26: `curl https://publicsuffix.org/list/public_suffix_list.dat \| grep azurecontainerapps` finds nothing, while `azurewebsites.net` is listed). So a page on any other container app is `same-site` and passes this layer. The JSON content type and the absence of CORS still stop the forged request, so this is not a hole, but R-05 counts three layers and the second does not cover the nearest attacker. Out of Scope excludes a custom domain, so the default host is the one in use. | Refuse every value except `same-origin` and `none` (and a missing header, for `curl`, the smoke check and the eval). Restate D-045, and add `same-site` → 403 to T004. Record the suffix-list fact as an assumption with its source. |
| F-04 | Medium | 6 inconsistency | spec US4, FR-009, Key Entities; research R-01; plan § The page (Trace); T017, T018 | What the trace view shows is not the same in three places. spec and plan: kind, sub-query, tool (name), chunk ids, tokens, model. T018: "tool arguments shown as `JSON.stringify` text". T017: a mocked trace whose "tool arguments and tool result" hold `<script>` text "shows them as text", so the result is shown too. R-01 says the tool result is the caller's own leave balance. Whether the page shows it is a privacy choice (NFR-006, D-042) that no artefact makes. | Decide whether `tool.args` and `tool.result_redacted` are shown. Write the answer in FR-009 and plan § Trace, and make T017 and T018 match. If they are not shown, T017 still tests that hostile values in them create no element. |
| F-05 | Medium | 3 underspecification | spec FR-015, Success Criteria; research R-04; plan § Security controls; T014 | FR-015 (only assigned users sign in, enforced by the platform) has no success criterion. Its one check is in T014: "if a second account exists, an unassigned user is refused". Without a second account nothing proves it. R-04 also quotes that the requirement does not apply to a Global Administrator, which the owner of a lab tenant is likely to be, so the owner's own sign-in proves nothing either way. T014's test line counts V1 to V4 only. | Add a criterion (SC-011): the setting reads back as `true` (`az ad sp show --query appRoleAssignmentRequired`), and a sign-in by an unassigned account is refused, or the record says that no second account was available. Make both rows of `verification.md` part of T014's test. |
| F-06 | Low | 3 underspecification | tasks header; T014; plan § Phases item 4 | T014 is in Phase 4 but waits for a merge, a deploy and the owner. Nothing says whether Phases 5 to 7 may start while T014 is open, or what happens to T010 and T011 (which pin `Return401`, unchanged `allowedApplications` and no client secret) when a fallback F1 to F3 is decided. | Say in the header that Phases 5 to 7 do not depend on T014, and that a decided fallback reopens T010 and T011. |
| F-07 | Low | 5 coverage | spec Overview ("The API contract of spec 001 does not change"), NFR-004, FR-007; plan § Components, § Errors, Coverage check (NFR-004); D-044, D-045 | The plan adds `GET /v1/session` and a `403` on `POST /v1/ask`, and the page handles `403`. No FR asks for either; they are traced to FR-003 and NFR-001 through D-044 and D-045. The coverage row for NFR-004 says "the old ones unchanged", yet `POST /v1/ask` gains a response. FR-007 lists no `403` message. | Add an FR for the session route and one for the cross-site refusal, add `403` to FR-007, and word NFR-004 as "unchanged for the existing callers". |
| F-08 | Low | 6 inconsistency | spec A-005; research R-01 | A-005 still says the trace holds "no passage text or personal data". R-01 found that it can hold the caller's own leave balance in redacted form. | Correct A-005 (see F-04). |
| F-09 | Low | 5 coverage | spec Success Criteria; FR-002, FR-008, FR-010 | FR-002 (length rule), FR-008 (mode default) and FR-010 (follow-up) have tests in T008, T017 and T019 but no success criterion. | Add them to SC-001 and SC-007, or add one criterion for US5. |
| F-10 | Low | 3 underspecification | T012 tests | `bash scripts/bootstrap.sh --dry-run` exits 1 today: "--alert-email <address> is required (or pass --no-budget)". With `--no-budget` it exits 0 and prints one GUID, the Azure CLI id of `infra/public-ids.txt` (both run in this session). The GUID line of the test is a description, not a command with a pass value. | Use `--dry-run --no-budget` in both commands, and give the GUID check as a pipeline that prints 0 for ids outside the all-zero role id and `infra/public-ids.txt`. |
| F-11 | Low | 2 ambiguity | T021, T022 | T021's test line is "runs the new tests; the findings they report are listed", which is not pass or fail, and "a sensible order" for Tab is not defined. T022 depends on what T021 finds. This shape is acceptable for an audit task, but the done state should be checkable. | T021: name the expected Tab order (question, mode, steps, Send, New conversation) and require the keyboard tests to pass and the axe findings to be listed. T022 stays as it is. |
| F-12 | Low | 6 inconsistency | plan § Test strategy (SC-002, SC-003); T008, T010, T015, T017 | plan names `tests/ui/test_rendering.py`; no task creates it (the hostile-value tests are in `test_ask.py` and `test_mode_trace.py`). plan puts the `401` test in `test_refusals_errors.py`; T015 has `422`, `503`, `500` and an abort, and `401` is in T010's `test_signin.py`. No task tests the page's message for a `403` from `POST /v1/ask`. | Align the file names in one direction, and add the `403` case to T015. |
| F-13 | Low | 6 inconsistency | spec SC-009; T023; `docs/doctest.yaml` header | SC-009 says "the new chapter's commands are in `docs/doctest.yaml`". T023 leaves out `make test-ui`, and the manifest's own rule leaves out `make run`. | Word SC-009 as "the chapter's commands that end by themselves and need no network or browser download". |
| F-14 | Low | 3 underspecification | plan § The page (header), § Sign-in flow; T010 | "Sign out" is shown only when the redirect marker is set. The marker is in `sessionStorage`, which is per tab, so a second tab with a valid session shows no "Sign out". Where `/.auth/logout` returns to is not stated. | Show "Sign out" whenever the run is not local (for example from a field of the `204` of `/v1/session`, or always on Azure), or accept the gap in the plan in one line. |

## The handoff's soft spots, judged

| Soft spot of H-033 | Verdict |
|---|---|
| plan § Phases and the merge points of tasks.md | They do not agree: F-01. |
| T014 in Phase 4 waits on the owner | Acceptable with one sentence in the header: F-06. |
| D-045 and `GET /v1/session` have no FR | Traceable through the decisions, but the spec should say it: F-07. |
| A-005 and R-01 | Stale line in the spec: F-08, and the open choice behind it: F-04. |
| T021 and T022 depend on what axe finds | Acceptable shape; the done state needs a checkable line: F-11. |

## Passes with nothing found

- **1 duplication.** The policy string, the size limit (60 000 bytes) and the sign-in steps appear in
  research, plan and tasks with the same values; the tasks refer to the plan instead of copying it.
- **4 invariants, other than F-03.** No secret, id or host name is planned into git; `Return401` stays
  and is asserted; no client secret; no new identity or role; the dev dependencies stay out of the image;
  the tasks that touch Azure start with `owner:` lines.

## Checked against the repository in this session

- `.github/workflows/ci.yml:167` is `needs: [lint, test, smoke-eval, deps, image, iac, doccheck]`, so
  T003's grep is right once `ui` is added.
- The Makefile has `run`, `ingest`, `smoke-local`, `shellcheck`, `tf-init` and `doccheck`; it has no
  `test-ui` or `ui-check` yet. `pyproject.toml` has `addopts = "-ra"` and packages `src/hrbot`.
- `tests/iac` runs on fixtures in CI and on the real plan in `deploy.yml` (`--plan-json`), so a drift
  between `main.tf` and the page's files is caught before the apply, not in the pull request.
- `docs/` ends at `05-eval-rigor.md`, so `06-ask-ui.md` is free.

## Next

`stf_reopen_phase {seq: 3, phase: "specify"}`. The fix session edits spec.md (F-05, F-07, F-08, F-09,
F-13), then research.md and plan.md (F-01, F-03, F-04, F-12, F-14), then tasks.md (F-01, F-02, F-04,
F-05, F-06, F-10, F-11, F-12), and advances each phase again. F-01, F-03 and F-04 need the owner's
choice and a decision in the plane (F-03 restates D-045). A second analysis then runs in a fresh
session.
