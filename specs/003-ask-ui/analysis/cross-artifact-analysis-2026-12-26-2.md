# Cross-artifact analysis: spec 003 ask-ui (second pass)

> 2026-12-26 · run `analyze-003-20261226-2` · fresh session (handoff H-035) · read-only on spec.md,
> research.md, plan.md and tasks.md · branch `fix/003-analyze-findings` at 6b641d8, not pushed ·
> artefact hashes match the plane · `stf_verify` clean
>
> The first pass is `cross-artifact-analysis-2026-12-26.md` (health 72, findings F-01 to F-14). The
> findings of this pass are numbered G-01 to G-08 so that the two sets cannot be confused.

## Result

**Passes the gate.** Health score **89** (the gate needs 80 or more), with **0 High** findings.

| Severity | Count | Points |
|---|---|---|
| Critical | 0 | 0 |
| High | 0 | 0 |
| Medium | 1 | −4 |
| Low | 7 | −7 |
| **Score** | | **89** |

Coverage is complete: each of FR-001 to FR-018, NFR-001 to NFR-007 and SC-001 to SC-012 has at least
one task, and each of the 25 tasks names a requirement or criterion. All fourteen findings of the first
pass are closed in every artefact they named, and the three owner decisions (D-048, D-049, D-050) read
the same in spec, research, plan and tasks. One fix brought a new error with it (G-01, from F-11).

None of the eight findings changes a requirement, a decision or the design. They are all in task
wording or test lines, and one in a plan sentence. They are listed for the implementing session, which
should settle G-01 and G-02 before it writes T021 and T013.

## Findings

| ID | Sev | Pass | Where | Finding | Fix |
|---|---|---|---|---|---|
| G-01 | Medium | 6 inconsistency | T021 plan line; plan § The page (Form, Accessibility); T022 | T021 pins the Tab order as "question, `rag`, `agentic`, "Show the steps", Send, New conversation". The plan asks for native radio buttons, and a radio group takes one Tab stop: "Tab and Shift + Tab: Move focus into and out of the radio group"; "If a radio button is checked, focus is set on the checked button"; the arrow keys move between the buttons ([APG radio group](https://www.w3.org/WAI/ARIA/apg/patterns/radio/), read 2026-12-26). So Tab goes from the question to `rag` and then to "Show the steps"; `agentic` is reached with an arrow key. A test written as T021 says fails on a correct page, and T022 ("no test is weakened") would then push the page away from native controls, against FR-014. The first pass asked for "question, mode, steps, Send, New conversation" (F-11); the fix split "mode" in two. | T021: the Tab order is question, the mode group (focus on the checked button), "Show the steps", Send, New conversation; a second keyboard test moves from `rag` to `agentic` with an arrow key. |
| G-02 | Low | 3 underspecification | T013 tests | The docker test uses `curl -sI`, which sends `HEAD`. A FastAPI route made with `@app.get` answers `HEAD` with `405` (run in this session on the repository's FastAPI: `HEAD /` 405, `GET /` 200). The test greps for the policy header and never looks at the status, so it shows nothing about `200`, and whether it prints 1 depends on where the header is set. The line also prints the container id and the container name beside the count. | Use `curl -s -D - -o /dev/null http://127.0.0.1:8010/` (a `GET`), require `200` in the status line and the policy header, and send the output of `docker run` and `docker rm` to `/dev/null`. |
| G-03 | Low | 3 underspecification | tasks header; T014; research R-03, R-04 | T014 says a failed check names "the fallback (F1 to F4)". The fallback for A-103 (an app role for applications, R-04) has no label, so it is outside that range. The header says a decided F1, F2 or F3 reopens T010 and T011. It does not say what F4 reopens (it changes `infra/app/main.tf`, `tests/iac` and the bootstrap step) or what the A-103 fallback reopens (it changes `scripts/bootstrap.sh`). | In the header: F4 reopens T010, T011 and T012; the A-103 fallback reopens T012. T014: "F1 to F4, or the A-103 fallback of R-04". |
| G-04 | Low | 2 ambiguity | spec FR-007; plan § Sign-in flow step 2, § The page (Errors); T010, T015 | Two wordings for a `403`. FR-007: "this account or this request is not allowed". Plan, for a `403` of `GET /v1/session`: "this account may not use the assistant". T010 looks for the "may not use" message, T015 for "their message". Nothing says whether these are one constant or two. | Say in T010 and T015 which constant each test quotes: one message for both, or a named second one for the session route. |
| G-05 | Low | 6 inconsistency | plan § Components (`app.py`); T004, T005; `src/hrbot/api/app.py` | The plan says `POST /v1/ask` answers `403` "before anything else". T005 puts the check "first in `ask`". The body is a parameter of `ask`, so FastAPI validates it before the function runs: a cross-site request with a wrong content type or an invalid body gets `422`, not `403`. The request is refused either way, so no control is weaker. T004 does not say that its `403` cases send a valid JSON body. | T004: the `403` cases send a valid JSON body, and one case with an invalid body accepts `403` or `422`. Or move the check to a dependency or the middleware, if `403` must come first. |
| G-06 | Low | 3 underspecification | T013, T002, T021, T025; verification.md rows A-106, A-107 | T013 records A-106 only in its `404` branch, and no test of T013 looks at the row. A-107 is recorded by T002 (Chromium only) and by T021 (axe under the policy); neither says which one sets the status. Both rows are caught only by T025's count, at the end of the second pull request. | T013: set the A-106 row to `verified` on the success path too. T021 sets the status of A-107; T002 writes its half into the result cell and leaves the status `open`. |
| G-07 | Low | 6 inconsistency | plan § Phases items 1 and 2; T002; research R-07 | The plan lists the fixture server under Foundational (phase 2), while its phase 1 already has a browser test that needs it; T002 (Phase 1) builds it. R-07 lists the mocked error cases as `401`, `422`, `503` and a network failure; the plan and T015 also have `403` and `500`. | No change to the frozen files is needed: tasks.md is the later artefact and is right. Note it in verification.md. |
| G-08 | Low | 3 underspecification | tasks header; T025; plan § Phases (pull request 1) | T025 runs every gate and reviews the diff of the second pull request. The first pull request carries the auth config change, the bootstrap step and the smoke checks, and it is deployed, but no task runs the gates in one session or reviews its diff for ids, host names and tenant values. Each task has its own tests and `ci-gate` runs the suites, so the gap is the review, not the gates. | Before the first pull request is opened, run the T025 commands that exist by then and the same diff review, and record it at the Phase 4 checkpoint. |

## The handoff's points, judged

| Point of H-035 | Verdict |
|---|---|
| F-01 to F-14 closed in every artefact, and the fixes agree | Closed. F-11's fix introduced G-01. F-06's fix leaves G-03. |
| `X-HRBot-Auth: platform` on the `204` of `GET /v1/session` against FR-017 | No conflict. The header names the deployment, not the caller, and R-03 says so. T004 (no header locally, header with `ENV=azure` and a valid principal), T005 and T010 (Sign out with the header, also without the marker; none without it) agree with the plan. |
| The status-cell convention and the counts | They agree. T001 writes 17 rows (A-101 to A-110, V1 to V4, SC-006, SC-011a, SC-011b). T014 settles 12, T013 A-106, T002 and T021 A-107, T021 A-109, T025 A-108, which leaves SC-006: 1 open at T025 and 0 at T024. Who sets the status of A-106 and A-107 is loose: G-06. |
| T012's three test pipelines were not run | Run in this session against today's script: `bash scripts/bootstrap.sh --dry-run --no-budget` exits 0, and the GUID pipeline prints 0. The order pipeline prints 0 today, as it should before the step exists. The dry run prints each `az` command on one line, so the pipelines will work on the new step. |
| A-110 (where `/.auth/logout` returns) | Has a row (T001), a check (T014, owner) and needs no fallback. |
| Spec pages and dashboard not republished | Republished at the end of this session. |

## Passes with nothing found

- **1 duplication.** The policy string, the 60 000 byte limit, the allow-list values and the sign-in
  steps have the same values wherever they appear; tasks refer to the plan sections.
- **4 invariants.** No secret, id or host name is planned into git, and T012, T014, T024 and T025 each
  test for it. `Return401` stays and is asserted. No client secret, no new identity, role or Azure
  resource. Actions pinned by the same SHAs; the job `ui` is in `ci-gate` with no `continue-on-error`.
  The idle-month cost is stated. Every task that touches Azure or Entra ID starts with `owner:` lines,
  and the order on Azure is the same in plan § CI/CD, § Phases, R-08, the tasks header and T014 (D-048).
- **5 coverage.** No requirement without a task, no task without a requirement, no criterion without a
  test or an owner's record.

## Checked against the repository in this session

- `sha256sum` of the four artefacts equals `artefacts` in `stf_get_spec`; `stf_verify` is clean.
- `.stf/export/decisions.json`: D-045 is `superseded`; D-048 rejects ALT-054; D-049 supersedes D-045
  and rejects ALT-055; D-050 rejects ALT-056.
- `.github/workflows/ci.yml:167` is `needs: [lint, test, smoke-eval, deps, image, iac, doccheck]`, and
  the `test` job runs `uv run pytest -q` with no `-m` of its own, so `addopts = "-ra -m 'not ui'"`
  keeps the browser tests out of it.
- `pyproject.toml` has `requires-python = ">=3.12,<3.13"` (axe-playwright-python needs 3.11 or later), a
  `dev` dependency group, and mypy on `src` only.
- In `src/hrbot/api/app.py` a refused request returns the `conversation_id` it was sent, so T019 ("a
  refused answer keeps the held id") and T020 ("set from each 200 response") agree.
- The Makefile has `smoke-local`, `shellcheck`, `tf-init`, `doccheck`, `gitleaks`; `docs/` ends at
  `05-eval-rigor.md`.

## Next

`stf_advance_phase {seq: 3, phase: "analyze", healthScore: 89, highFindings: 0}`. The spec is then
`done` and implementation may start with `/stf:implement 3`. G-01 to G-08 go into the handoff. G-01,
G-02, G-03 and G-06 are edits to tasks.md; the implementing session makes them with the owner's go
before T013 and T021, and re-imports the tasks.
