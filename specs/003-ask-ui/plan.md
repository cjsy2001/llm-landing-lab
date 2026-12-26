# Plan: Ask UI

> seq: 003 · ask-ui · phase: plan · 2026-12-26 · inputs: spec.md, research.md (R-01..R-08),
> D-039 (hosting), D-040 (sign-in), D-041 (assigned users), D-042 (trace), D-043 to D-047 (this plan),
> D-048 (order on Azure), D-049 (fetch-site allow-list, supersedes D-045), D-050 (trace view)
>
> Amended on 2026-12-26 after the first analysis (`analysis/cross-artifact-analysis-2026-12-26.md`,
> findings F-01 to F-05, F-07, F-12, F-14).
>
> This file and research.md are frozen once the plan phase is complete. A fact found later goes to
> `specs/003-ask-ui/verification.md`.

## Summary

The container app of spec 001 serves one page of three plain files. The page asks `POST /v1/ask` on its
own origin and shows the answer, citations, refusals, errors and the step trace as text. On Azure the
built-in authentication signs the browser in with Microsoft Entra ID and keeps a session cookie; the
page's script never holds a token. `Return401` stays, so a request without a sign-in still gets `401`.
Sign-in is limited to users assigned to the application. No Azure resource is added. Whether the
built-in authentication behaves as the docs suggest is checked on the deployment after the first pull
request is merged and deployed (D-048), with named fallbacks that each need the owner's decision.

## Architecture <!-- Source: spec.md#FR-001..FR-018 -->

```mermaid
flowchart LR
  subgraph browser["Browser"]
    page["index.html + app.js + app.css<br/>no token, no library"]
  end
  subgraph ca["Container app ca-llmlab-api"]
    auth["Built-in authentication<br/>Return401, excluded: /healthz, /, /ui/app.js, /ui/app.css"]
    app["FastAPI app<br/>GET / and /ui/*  (CSP headers)<br/>GET /v1/session  204 or 401<br/>POST /v1/ask  (same-origin browsers only)"]
    auth -->|"X-MS-CLIENT-PRINCIPAL"| app
  end
  entra["Microsoft Entra ID<br/>app registration: ID tokens, redirect URI<br/>assignment required"]
  page -->|"GET /, /ui/*"| auth
  page -->|"GET /v1/session, POST /v1/ask<br/>session cookie"| auth
  page -->|"401: /.auth/login/aad?post_login_redirect_uri=/"| auth
  auth <-->|"sign-in, ID token"| entra
  cli["Azure CLI token, deploy identity<br/>(existing callers)"] -->|"Authorization: Bearer"| auth
  boot["scripts/bootstrap.sh (owner)"] --> entra
  tf["infra/app/main.tf (deploy workflow)"] --> auth
```

## Components

| Path | Change | Requirement |
|---|---|---|
| `src/hrbot/ui/__init__.py`, `src/hrbot/ui/static/index.html`, `app.js`, `app.css` | new: the page (see "The page") | FR-001, FR-002, FR-006 to FR-011, FR-013, FR-014 |
| `src/hrbot/ui/routes.py` | new: `mount_ui(app)` adds `GET /` (index.html) and `/ui` (`StaticFiles`, no symlinks); `STATIC_PATHS` lists the served paths; the header values of "Response headers" | FR-005, FR-012 |
| `src/hrbot/api/app.py` | calls `mount_ui`; adds `GET /v1/session` (on Azure its `204` carries `X-HRBot-Auth: platform`); the existing middleware adds the security headers; `POST /v1/ask` answers `403` to a `Sec-Fetch-Site` other than `same-origin` or `none` before anything else | FR-003, FR-004, FR-012, FR-017, FR-018, NFR-001 |
| `infra/app/main.tf` | `excludedPaths` = `/healthz` plus the page's paths from one local list | FR-003, FR-005 |
| `tests/iac/plan_checks.py`, `tests/iac/fixtures/` | assert `Return401`, and that `excludedPaths` is exactly `/healthz` plus `STATIC_PATHS` | FR-004, FR-005 |
| `scripts/bootstrap.sh` | new step: ID-token issuance, web redirect URI, role assignments, then assignment required and its read-back (R-04); `--dry-run` covers it | FR-003, FR-015, NFR-002, SC-011 |
| `scripts/smoke.sh` | two checks added: `GET /` is `200` with the content security policy and without a token; `GET /v1/session` without a token is `401` | FR-004, FR-005, SC-005 |
| `scripts/check_ui.py` | new, standard library: scans the three files for HTML sinks, `eval`, host names and `localStorage`; prints the total size | FR-011, FR-013, NFR-006, NFR-007, SC-008 |
| `tests/unit/test_ui_routes.py`, `tests/unit/test_check_ui.py`, `tests/integration/test_ui_api.py` | new: headers, `/v1/session`, the fetch-site allow-list, content type, the scan itself | FR-017, FR-018, SC-004, SC-008 |
| `tests/ui/conftest.py`, `tests/ui/test_*.py` | new: browser tests behind the marker `ui` (see "Test strategy") | SC-001, SC-002, SC-003, SC-007, SC-010, SC-012 |
| `pyproject.toml`, `uv.lock` | dev group: `pytest-playwright==0.10.0`, `axe-playwright-python==0.1.10`; marker `ui`; `addopts = "-ra -m 'not ui'"` | NFR-005 |
| `Makefile` | `test-ui`, `ui-check` (`scripts/check_ui.py`); `make run` already serves the page | US6 |
| `.github/workflows/ci.yml` | job `ui`, added to the `needs` of `ci-gate`; the `image` job also asks the built image for `/` | NFR-005, A-106 |
| `Dockerfile` | no change expected: the files are in the wheel (A-106); if the image job shows otherwise, the fix is in `pyproject.toml` | FR-005 |
| `docs/06-ask-ui.md`, `README.md`, `docs/00-architecture.md`, `docs/doctest.yaml` | new chapter; a row in the README table; the diagram gains the page; `make ui-check` and the header test in the manifest | FR-016, SC-009 |
| `specs/003-ask-ui/verification.md` | the checks V1 to V4, the bootstrap run, SC-006, SC-011, every assumption's outcome | SC-006, SC-011 |

No entity is added. `AskRequest`, `AskResponse` and `Trace` are used as they are.

### The page <!-- Source: spec.md#FR-001, FR-002, FR-006..FR-011, FR-013, FR-014 -->

One document, no router. Regions, top to bottom: a header with "Sign out" (a fixed link to
`/.auth/logout`, shown when the `204` of `/v1/session` carries `X-HRBot-Auth: platform`, which only the
Azure deployment sends; a local run never shows it, and a second tab with a valid session does);
the conversation (a list of turns); a status line; the form.

- **Form.** A labelled `textarea` (`maxlength="2000"`), a counter, radio buttons `rag` (default) and
  `agentic`, a checkbox "Show the steps", a "Send" button, a "New conversation" button. An empty or
  over-long question is not sent, and the status line says why (FR-002).
- **Request.** `fetch("/v1/ask", {method: "POST", headers: {"Content-Type": "application/json"},
  credentials: "same-origin", body})` with exactly `question`, `mode`, `debug`, and `conversation_id`
  when one is held (FR-001, FR-010).
- **Answer.** The answer text; under it a list of citations, each with `document_id` and `snippet`
  (FR-001). With `refused: true`: the fixed message for the code and no citations (FR-006). An unknown
  code gets a generic refusal message.
- **Trace.** With the switch on and a `trace` in the response: latency, and a list of steps showing
  kind, sub-query, tool name, tool arguments (as `JSON.stringify` text), the redacted tool result, chunk
  ids, tokens and model (FR-009, D-050). With the switch off, `debug` is
  `false` and nothing is shown.
- **Errors.** Fixed messages for `401`, `403`, `422`, `503`, any other status and a network failure,
  each followed by the `X-Request-ID` of the response when there is one (FR-007). Never the body.
- **Rendering.** Every API value goes through `textContent` on an element made with `createElement`
  (FR-011). No value becomes an attribute that the browser loads or runs.
- **Accessibility.** Native controls with `<label>`; the conversation is `role="log"` with
  `aria-live="polite"`; the status line is `role="status"`, and an error is `role="alert"`; focus
  returns to the question after an answer; everything works with Tab, Enter and Space (FR-014).
- **State.** `conversation_id` and the turns are variables of the page. "New conversation" drops both
  (FR-010). `sessionStorage` holds only the redirect marker of R-03, whose one use is to stop a second
  automatic redirect.

Messages are constants at the top of `app.js`, so the tests and the chapter quote one place.

### Sign-in flow <!-- Source: spec.md#FR-003, FR-004, FR-015, FR-017, spec.md#US2 -->

1. The browser asks for `/`. The path is excluded, so the page loads without a session.
2. The page calls `GET /v1/session`. `204`: ready, and "Sign out" is shown when the response carries
   `X-HRBot-Auth: platform`. `403`: "this account may not use the assistant". `401`: if the marker is not set, set it and go to
   `/.auth/login/aad?post_login_redirect_uri=/`; if it is set, show "Sign in" as a link and a message.
3. Entra ID signs the user in. An unassigned user is stopped there (D-041). The platform sets the
   session cookie and returns to `/`.
4. `POST /v1/ask` carries the cookie. The platform adds `X-MS-CLIENT-PRINCIPAL`; the app reads the
   object id as it does today. A `401` later (the session ended) clears the marker and shows "Sign in".
5. Locally there is no platform: `/v1/session` is `204` without the header and the demo principal
   answers.

### Response headers <!-- Source: spec.md#FR-012 -->

| Response | Headers |
|---|---|
| `/` and `/ui/*` | `Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`, `Cache-Control: no-cache` |
| every response of the app | `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Request-ID` (existing) |

`index.html` has no inline script or style, so the policy needs no hash and no nonce. The page names no
host: `connect-src 'self'` is the list of hosts it may connect to.

## Azure resources <!-- Source: spec.md#NFR-002, spec.md#NFR-003, .claude/rules/azure.md -->

None is added, renamed or resized. Changed:
- the auth config child resource of `ca-llmlab-api` (`excludedPaths`), through the deploy workflow;
- the Entra app registration `llmlab-api` and its service principal, through `scripts/bootstrap.sh`
  run by the owner: ID-token issuance on, one web redirect URI, default-role assignments, assignment
  required. No client secret, no new app registration, no new identity, no role at any Azure scope.

Region, subscription and naming are those of spec 001 (D-002 and its neighbours); nothing new is decided.

## Cost <!-- Source: spec.md#NFR-003 -->

An idle month costs what it did after spec 001: no resource is added and `min_replicas` stays 0. The
Entra ID changes have no listed price on the pages read (A-108). Use adds only the requests for three
small files per page load. Browser tests run on GitHub-hosted runners and call no Azure service.

## Security controls <!-- Source: spec.md#NFR-001, NFR-002, NFR-006, FR-011, FR-012, FR-013, .claude/rules/security.md -->

| Control | Where | Test |
|---|---|---|
| No token in the page; session cookie set by the platform | sign-in flow, D-040 | `scripts/check_ui.py` (no `localStorage`, no `Authorization`); SC-006 |
| `401` without a sign-in, for the page's API calls and for the old callers | auth config `Return401`; app's own check | `tests/iac`; `scripts/smoke.sh`; `tests/integration/test_ui_api.py` |
| Only assigned users sign in | Entra ID, `scripts/bootstrap.sh` | SC-011: the setting reads back `true`; an unassigned account is refused when a second account exists; both recorded in `verification.md` |
| Request from another origin refused, `same-site` included (D-049) | `POST /v1/ask`: `Sec-Fetch-Site` allow-list (`same-origin`, `none`, or no header), JSON content type, no CORS | `tests/integration/test_ui_api.py` |
| Output as text only, tool arguments and tool result included | `app.js` | browser tests with `<script>` and `<img onerror>` text (SC-003); `scripts/check_ui.py` |
| Content security policy, `nosniff`, `Referrer-Policy`, no framing | `src/hrbot/ui/routes.py`, middleware | `tests/unit/test_ui_routes.py` (SC-004); smoke check |
| No third-party request, no analytics | three own files | `scripts/check_ui.py`; a browser test that fails on any request to another origin |
| No secret, id or host name in git | bootstrap reads them at run time; Terraform takes the client id from a secret | `make gitleaks`; the existing GUID check of `infra/` |
| Dependencies pinned and scanned | dev group in `uv.lock` | the `deps` job (OSV) |
| Gates fail closed | job `ui` in `ci-gate` | `scripts/check_workflows.sh` |
| Least privilege | no new identity or role; the API accepts no new client application | `tests/iac` (`allowedApplications` unchanged, unless fallback F2 is decided) |

The docs' advice against the implicit flow is accepted in D-040 and stated in the chapter with its
reason and the fallback (ALT-048, ALT-053).

## Test strategy <!-- Source: spec.md#SC-001..SC-012 -->

| Criterion | Test | Command |
|---|---|---|
| SC-001 | `tests/ui/test_ask.py`: ask on the stub, find the answer and a citation; the length rule | `make test-ui` |
| SC-002 | `tests/ui/test_refusals_errors.py`: off-topic on the stub; `403`, `422`, `503`, `500` and a network failure through `page.route`. The `401` cases are in `tests/ui/test_signin.py` | `make test-ui` |
| SC-003 | `tests/ui/test_ask.py` (hostile answer and snippet) and `tests/ui/test_mode_trace.py` (hostile sub-query, tool arguments and tool result): they appear as text; no new element, no dialog, no request | `make test-ui` |
| SC-004 | `tests/unit/test_ui_routes.py`: the headers of `/` and `/ui/app.js` | `uv run pytest tests/unit/test_ui_routes.py -q` |
| SC-005 | `scripts/smoke.sh` checks 2 and the two new ones | deploy workflow; `curl` by the owner |
| SC-006 | the owner signs in, asks once per mode | recorded in `verification.md` |
| SC-007 | `tests/ui/test_mode_trace.py`: `rag` selected on load; request bodies from the recorder; steps and latency on the page | `make test-ui` |
| SC-008 | `scripts/check_ui.py`, and its own tests with a bad file | `make ui-check` |
| SC-009 | the existing gates | `make doccheck`, `uv run pytest -q`, `make gitleaks`, `bash scripts/check_workflows.sh` |
| SC-010 | `tests/ui/test_accessibility.py`: axe on three states, no `serious` or `critical` finding; a keyboard-only run of ask and new conversation | `make test-ui` |
| SC-011 | the owner reads the setting back and tries an unassigned account when one exists | recorded in `verification.md` |
| SC-012 | `tests/ui/test_followup.py`: two questions, the second body from the recorder; "New conversation" | `make test-ui` |

Tests come first in every phase and are seen to fail. The fixture server uses a temporary index and
never touches `data/index/`.

## CI/CD <!-- Source: spec.md#NFR-005, spec.md#SC-009 -->

- `ci.yml`: new job `ui` (checkout and `setup-uv` pinned as in the other jobs, `uv sync --locked`,
  `uv run python -m playwright install --with-deps chromium`, `make test-ui`); `ci-gate` needs it. The
  `image` job adds one `curl` for `/` on the running container and checks the policy header.
- `deploy.yml`: no new job, permission or secret. The auth config change rides on the `app` job; its
  plan assertion and the smoke check cover it.
- Order on Azure (D-048): the pull request that changes the auth config is merged and deployed and its
  smoke check passes; then the owner runs the bootstrap step, the smoke check again, V1 to V4 and
  SC-011. SC-006 is the owner's check on the finished page, after the second pull request is deployed.
  Every push, pull request and merge needs the owner's go, and no Azure call is made without the owner
  in the session.

## Phases <!-- Source: spec.md#US1..US6 -->

1. **Setup**: branch `feat/003-ask-ui-signin`, dev dependencies and the marker, `make test-ui`, the CI
   job with one placeholder browser test, `verification.md` stub.
2. **Foundational**: `src/hrbot/ui/routes.py`, the three files as a skeleton, the headers,
   `GET /v1/session`, the fetch-site allow-list, `scripts/check_ui.py`, the fixture server.
3. **US1 Ask and read**: form, request, answer and citations, the length rule.
4. **US2 Sign in**: the sign-in flow in the page, `excludedPaths` and its plan assertion, the bootstrap
   step, the smoke checks. After the first pull request is merged and deployed, with the owner:
   bootstrap run, smoke check, V1 to V4, SC-011. A failed check stops that task at its fallback until
   the owner decides; a decided fallback reopens the tests and code that pinned the old behaviour.
   Phases 5 to 7 do not depend on this owner step and can go on meanwhile.
5. **US3 Refusals and errors**: the messages and the request id.
6. **US4 Mode and trace**: mode choice, trace switch, the steps.
7. **US5 Follow-up**: `conversation_id`, "New conversation".
8. **US6 A reader can check it**: accessibility test and fixes, chapter, README, doctest.
9. **Polish**: full gates, size figure and review before the second pull request merges; after its
   deploy, the owner's check SC-006 and its record.

Three pull requests, each from its own branch:
1. `feat/003-ask-ui-signin`: phases 1 to 3 and the code of phase 4. Nothing in it calls Azure.
2. `feat/003-ask-ui-page`: the record of the owner's phase 4 checks, phases 5 to 8, and the review of
   phase 9.
3. `docs/003-ask-ui-verified`: the record of SC-006 in `verification.md` and the plane export, after
   the second pull request is deployed. It changes no code.

## Coverage check

| Requirement | Plan section |
|---|---|
| FR-001, FR-002 | The page (Form, Request, Answer) |
| FR-003 | Sign-in flow; Components (`bootstrap.sh`, `/v1/session`); research R-03 |
| FR-004 | Sign-in flow; Security controls; Components (`smoke.sh`, `tests/iac`) |
| FR-005 | Components (`routes.py`, `main.tf`); Azure resources; research R-02 |
| FR-006, FR-007 | The page (Answer, Errors) |
| FR-008, FR-009 | The page (Form, Trace) |
| FR-010 | The page (Request, State) |
| FR-011 | The page (Rendering); Security controls |
| FR-012 | Response headers |
| FR-013 | Components (`check_ui.py`); research R-06 |
| FR-014 | The page (Accessibility); Test strategy SC-010 |
| FR-015 | Sign-in flow step 3; Components (`bootstrap.sh`); research R-04 |
| FR-016 | Components (docs) |
| FR-017 | Sign-in flow step 2; Components (`app.py`); research R-03 |
| FR-018 | Components (`app.py`); Security controls; research R-05 |
| NFR-001, NFR-002, NFR-006 | Security controls |
| NFR-003 | Cost |
| NFR-004 | Components (`app.py`: one new route; `POST /v1/ask` unchanged for a caller without `Sec-Fetch-Site`, and `403` only for a browser request from another origin) |
| NFR-005 | CI/CD; research R-07 |
| NFR-007 | Components (`check_ui.py` size); research R-08 |

Every output has a delivery: the page by the image and the deploy workflow, the auth change by
Terraform in the `app` job, the Entra ID change by `scripts/bootstrap.sh`, the tests by `make test-ui`
and the job `ui`, the chapter by `docs/06-ask-ui.md` under `make doccheck`.
