# Tasks: Ask UI

> seq: 003 · ask-ui · from plan.md and research.md · 2026-12-26
>
> plan.md and research.md are frozen: a fact found during a task goes to `specs/003-ask-ui/verification.md`.
> A plan line that starts with `owner:` needs the repo owner (Azure login, pushes, merges). No task before
> T014 calls Azure or Entra ID.
>
> Merge points (plan.md § Phases, D-048), three pull requests:
> 1. branch `feat/003-ask-ui-signin`: T001 to T013. It is merged and deployed, and its smoke check passes.
> 2. T014 then runs with the owner. Its record, T015 to T023 and T025 are on branch `feat/003-ask-ui-page`.
>    T015 to T020 (Phases 5 to 7) do not depend on T014 and can be done while it waits for the owner.
> 3. T024 runs with the owner after the second pull request is deployed. Its record is on branch
>    `docs/003-ask-ui-verified`, which changes only verification.md and `.stf/export/`.
>
> A check of T014 that fails stops T014 at its fallback (research.md R-03, R-04) until the owner decides; no
> fallback is applied without a decision. A decided fallback F1, F2 or F3 reopens T010 and T011, whose tests
> pin `Return401`, the unchanged `allowedApplications` and the absence of a client secret. A decided F4
> reopens T010, T011 and T012 (it changes `infra/app/main.tf`, `tests/iac` and the bootstrap step). The
> fallback for A-103 (an app role for applications, research.md R-04) reopens T012.
>
> Every row of verification.md has a status cell: `open`, `verified`, `accepted`, `failed` or
> `not available`. An unsettled row reads `| open |`, so `grep -c '| open |'` counts what is left.
>
> Amended on 2026-12-26 after the first analysis (findings F-01, F-02, F-04, F-05, F-06, F-10, F-11, F-12,
> F-14). No task id was renumbered; T024 moved behind T025.
>
> Amended on 2026-12-26 after the second analysis (`analysis/cross-artifact-analysis-2026-12-26-2.md`,
> findings G-01, G-02, G-03, G-06), with the owner's go. No task id was renumbered.

## Phase 1: Setup

- [X] T001 Create specs/003-ask-ui/verification.md (SC-006, SC-011) {haiku/low}
  - objective: a place for facts found during the tasks, the checks V1 to V4, SC-006, SC-011 and the outcome of every assumption A-101 to A-110
  - plan: write verification.md with a table (id, task, status, date, source, result) and one row each for A-101 to A-110, V1 to V4, SC-006, SC-011a (the setting reads back `true`) and SC-011b (an unassigned account is refused), 17 rows, each with the status cell `| open |`; a line above the table lists the five status values of the tasks header; no id, host name or tenant value in it
  - tests: `grep -c '| open |' specs/003-ask-ui/verification.md` prints 17; `grep -Ec '^\| (A-1(0[1-9]|10)|V[1-4]|SC-006|SC-011[ab]) ' specs/003-ask-ui/verification.md` prints 17
- [X] T002 Add the browser test tooling and the fixture server in pyproject.toml, uv.lock, Makefile and tests/ui/conftest.py (NFR-005) {sonnet/medium}
  - objective: `make test-ui` runs browser tests against a local server with the stub provider, and the default pytest run stays free of a browser (D-047, research.md R-07)
  - plan: `uv add --dev pytest-playwright==0.10.0 axe-playwright-python==0.1.10`; register the marker `ui` and set `addopts = "-ra -m 'not ui'"`; Makefile targets `test-ui` (`uv run pytest tests/ui -m ui -q`) and `ui-check` (added to .PHONY; the script comes in T007); tests/ui/conftest.py: a session fixture that ingests data/corpus with the stub provider into a temporary index, starts the app with uvicorn on a free port of 127.0.0.1 wrapped in an ASGI recorder that keeps each request body of `POST /v1/ask`, and stops it; tests/ui/test_server.py with one `ui` test that opens `/healthz` in the browser and finds `"status":"ok"`; install the browser with `uv run python -m playwright install --with-deps chromium` and write into the result cell of the A-107 row of verification.md whether only Chromium was installed, leaving its status `open` (T021 settles the row); the fixture never touches data/index/
  - tests: `make test-ui` passes with 1 test; `uv run pytest -q` passes and runs no test of tests/ui (they are deselected); `uv run ruff check --no-cache . && uv run mypy` pass; `uv lock --check` exits 0
- [X] T003 Add the job ui to .github/workflows/ci.yml (NFR-005, NFR-001) {sonnet/medium}
  - objective: the browser tests gate every pull request and fail closed
  - plan: job `ui` with checkout and setup-uv pinned by the same SHAs as the other jobs, `uv sync --locked`, `uv run python -m playwright install --with-deps chromium`, `make test-ui`; add `ui` to the `needs` of `ci-gate`; no `continue-on-error`; no secret and no Azure login in the job
  - tests: `bash scripts/check_workflows.sh` exits 0; `grep -c 'needs: \[lint, test, smoke-eval, deps, image, iac, doccheck, ui\]' .github/workflows/ci.yml` prints 1

## Phase 2: Foundational

- [X] T004 Write tests for the page routes, the response headers, the session route and the fetch-site allow-list in tests/unit/test_ui_routes.py and tests/integration/test_ui_api.py (FR-004, FR-005, FR-012, FR-017, FR-018, NFR-001, NFR-004, SC-004) {sonnet/medium}
  - objective: fix the behaviour of plan.md § Response headers and research.md R-03 and R-05 before the code exists (D-044, D-049)
  - plan: tests with the app's test client: `GET /` is 200 `text/html`; `GET /ui/app.js` and `/ui/app.css` are 200; `/ui/../` and a symlink are not served; `/` and `/ui/*` carry exactly the content security policy of plan.md, with no `unsafe-inline` and no `unsafe-eval`, and `Cache-Control: no-cache`; every response (also `/healthz`, `/v1/ask`, a 404) carries `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`; `/docs` carries no content security policy; `STATIC_PATHS` equals `/` plus `/ui/<file>` for every file in src/hrbot/ui/static except index.html; `GET /v1/session` is 204 with an empty body and no `X-HRBot-Auth` header locally, 401 with `ENV=azure` and no principal header, 204 with `X-HRBot-Auth: platform` and an empty body with `ENV=azure` and a valid header; `POST /v1/ask` with `Sec-Fetch-Site: cross-site`, `same-site` or any other unknown value is 403 before the principal is read, and with `same-origin`, `none` or no header behaves as before; a JSON body sent as `text/plain` is not accepted (pins FastAPI's strict content type); no response has an `Access-Control-Allow-Origin` header; the existing tests of `/v1/ask` and `/healthz` stay unchanged
  - tests: `uv run pytest tests/unit/test_ui_routes.py tests/integration/test_ui_api.py -q` fails on the new tests only, apart from the content-type test, which may already pass
- [X] T005 Implement the page routes, headers, session route and fetch-site allow-list in src/hrbot/ui/routes.py and src/hrbot/api/app.py, with skeleton files in src/hrbot/ui/static (FR-004, FR-005, FR-012, FR-017, FR-018, NFR-001, NFR-004) {sonnet/high}
  - objective: the app serves a page skeleton with the security headers, and `POST /v1/ask` refuses a browser request from another origin, a same-site one included (D-043, D-044, D-049)
  - plan: src/hrbot/ui/__init__.py; routes.py with `STATIC_DIR`, `STATIC_PATHS`, the header constants and `mount_ui(app)` (`GET /` returns index.html, `/ui` is `StaticFiles(directory=STATIC_DIR)` without symlinks); index.html, app.js, app.css as a skeleton with a title, a `main` element and no inline script or style; in app.py call `mount_ui`, add `GET /v1/session` using `resolve_principal` (204, with `X-HRBot-Auth: platform` when `ENV=azure`), set the headers in the existing middleware, and check `Sec-Fetch-Site` first in `ask` against the allow-list `same-origin`, `none` or absent; `AskRequest`, `AskResponse` and `/healthz` are not changed
  - tests: `uv run pytest -q` passes; `uv run ruff check --no-cache . && uv run mypy` pass; `make smoke-local` prints `smoke-local: ok`
- [X] T006 [P] Write tests for the page scan in tests/unit/test_check_ui.py (FR-011, FR-013, NFR-006, NFR-007, SC-008) {sonnet/medium}
  - objective: the scan rejects an unsafe page file before the page is written
  - plan: tests that run scripts/check_ui.py on temporary directories: a clean set exits 0 and prints the total size in bytes; each of `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `new Function`, `localStorage`, `Authorization`, an `http://` or `https://` reference, an inline `<script>` body, an inline `style` attribute and an `on…=` attribute in index.html exits 1 and names the file and line; a total above 60000 bytes exits 1; a missing directory exits 2
  - tests: `uv run pytest tests/unit/test_check_ui.py -q` fails on every test (the script does not exist)
- [X] T007 Implement scripts/check_ui.py and wire make ui-check (FR-011, FR-013, NFR-006, NFR-007, SC-008) {sonnet/medium}
  - objective: one command proves that the page has no HTML sink, no third-party reference, no token storage and stays small (research.md R-06, R-08)
  - plan: standard library only; default directory src/hrbot/ui/static, `--dir` to override; the rules of T006; output one line per finding and a last line `check-ui: ok, N files, B bytes`; Makefile `ui-check` runs it
  - tests: `uv run pytest tests/unit/test_check_ui.py -q` passes; `make ui-check` prints `check-ui: ok`

## Phase 3: US1 Ask and read

- [X] T008 [US1] Write browser tests for asking and reading in tests/ui/test_ask.py (FR-001, FR-002, FR-011, SC-001, SC-003) {sonnet/medium}
  - objective: fix what a signed-in employee sees for one question, and that API values are shown as text
  - plan: `ui` tests: ask the parental-leave question on the stub and find the answer text and at least one citation with its document id and snippet (SC-001); the recorded body has exactly `question`, `mode: "rag"`, `debug: false`; an empty question and one of 2001 characters are not sent and the status line says why; with `page.route` serve an answer and a snippet that contain `<script>window.__x=1</script>` and `<img src=x onerror="window.__x=1">`: both appear as text, `window.__x` is undefined, no `script` or `img` element was added and no dialog opened (SC-003); a test that fails when the page makes any request to another origin
  - tests: `make test-ui` fails on the new tests only
- [X] T009 [US1] Implement the form, the request, the answer and the citations in src/hrbot/ui/static/index.html, app.js and app.css (FR-001, FR-002, FR-011, FR-013) {sonnet/high}
  - objective: US1 works on a local run with the stub provider
  - plan: plan.md § The page (Form, Request, Answer, Rendering): labelled textarea with `maxlength`, counter, Send button, the conversation list, the status line; `fetch` with `credentials: "same-origin"`; every API value through `textContent` and `createElement`; messages as constants at the top of app.js; no library, no inline script or style
  - tests: `make test-ui` passes; `make ui-check` prints `check-ui: ok`; `uv run pytest -q` passes

## Phase 4: US2 Sign in

- [X] T010 [US2] Write tests for the sign-in flow and the excluded paths in tests/ui/test_signin.py, tests/iac/plan_checks.py and tests/iac/fixtures (FR-003, FR-004, FR-005, FR-007, FR-017) {sonnet/medium}
  - objective: fix the page's behaviour on 401 and 403, and that the auth config excludes exactly the page's paths with `Return401` kept (D-043, D-044)
  - plan: `ui` tests with `page.route`: `GET /v1/session` 401 makes the browser go to `/.auth/login/aad?post_login_redirect_uri=/` (the route answers a stub page) exactly once; with the marker set a second 401 shows a "Sign in" link and a message and does not navigate; 403 shows the "may not use" message; 204 with `X-HRBot-Auth: platform` shows the form and a "Sign out" link to `/.auth/logout`, also when the marker is not set (a second tab); 204 without the header shows the form and no "Sign out"; a 401 from `POST /v1/ask` clears the marker and shows "Sign in"; `sessionStorage` holds only the marker. Plan checks: `excludedPaths` equals `/healthz` plus `STATIC_PATHS`, `unauthenticatedClientAction` is `Return401`, `allowedApplications` is unchanged, no `clientSecretSettingName`; a fixture with a missing page path and one with an extra path fail
  - tests: `make test-ui` and `uv run pytest tests/iac -q` fail on the new tests only
- [X] T011 [US2] Implement the sign-in flow in src/hrbot/ui/static/app.js and the excluded paths in infra/app/main.tf (FR-003, FR-004, FR-005, FR-007, FR-017) {sonnet/high}
  - objective: the page starts sign-in by itself once, and the platform serves the page's files without a session while every other path keeps `Return401`
  - plan: plan.md § Sign-in flow in app.js and index.html; in main.tf a local list of the page's paths, concatenated with `/healthz` into `excludedPaths`, with a comment that tests/iac compares it with src/hrbot/ui/static; `terraform fmt`; update the fixtures of tests/iac
  - tests: `make test-ui` passes; `uv run pytest tests/iac -q` passes; `terraform -chdir=infra/app fmt -check` and `make tf-init TF_ROOT=app TF_BACKEND=false && terraform -chdir=infra/app validate` exit 0; `make ui-check` prints `check-ui: ok`
- [X] T012 [US2] Add the sign-in and assignment step to scripts/bootstrap.sh (FR-003, FR-015, NFR-001, NFR-002, SC-011) {opus/high}
  - objective: the app registration can sign a browser in without a client secret, and only assigned users and the two existing callers get a token (D-040, D-041, D-046)
  - plan: a new numbered section after the service principal exists, idempotent and covered by `--dry-run`: read the container app's host name with `az` (skip the redirect URI with a notice when the app is not deployed yet); `az ad app update --enable-id-token-issuance true --web-redirect-uris https://<host>/.auth/login/aad/callback`; assign the default app role (the all-zero id) on the API's service principal through `POST /servicePrincipals/{id}/appRoleAssignedTo` to the signed-in user, the deploy identity's principal and each object id in `ASK_UI_USERS`, skipping an existing assignment; only after every assignment succeeded `az ad sp update --id <app id> --set appRoleAssignmentRequired=true`, then read it back with `az ad sp show --id <app id> --query appRoleAssignmentRequired -o tsv` and print `assignment required: <value>`; print the rollback command (`--set appRoleAssignmentRequired=false`); print no object id, host name or tenant value, and write none to a file; no client secret is created; update the header comment and the usage text
  - tests: `make shellcheck` exits 0; `bash scripts/bootstrap.sh --dry-run --no-budget` exits 0; `bash scripts/bootstrap.sh --dry-run --no-budget | grep -E 'appRoleAssignedTo|appRoleAssignmentRequired=true' | tail -1 | grep -c 'appRoleAssignmentRequired=true'` prints 1 (the setting comes after every assignment); `bash scripts/bootstrap.sh --dry-run --no-budget | grep -Eo '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' | grep -vxF -e 00000000-0000-0000-0000-000000000000 -f <(grep -E '^[0-9a-f-]{36}$' infra/public-ids.txt) | wc -l` prints 0 (no id other than the all-zero role id and the public ids); `make gitleaks` finds no leak
- [X] T013 [US2] Add the page checks to scripts/smoke.sh and to the image job of .github/workflows/ci.yml (FR-004, FR-005, SC-005) {sonnet/medium}
  - objective: every deploy proves that the page is served with its policy and that the API still answers 401 without a sign-in; the built image proves that the files are in the wheel (A-106)
  - plan: smoke.sh: after check 2, `GET /` without a token is 200 and its headers hold the content security policy with `frame-ancestors 'none'`; `GET /v1/session` without a token is 401; renumber the progress lines and the header comment; ci.yml image job: one `curl` of `/` on the running container that requires 200 and the policy header; if the image answers 404, fix the wheel contents in pyproject.toml; in both cases set the A-106 row of verification.md to `verified` with the date and what was seen
  - tests: `make shellcheck` exits 0; `bash scripts/check_workflows.sh` exits 0; `make ingest && docker build -t hrbot:dev . && docker run -d --rm --name hrbot-ui --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges -p 127.0.0.1:8010:8000 hrbot:dev >/dev/null && sleep 5 && curl -s -D - -o /dev/null http://127.0.0.1:8010/ | grep -Eci '^HTTP/[0-9.]+ 200|^content-security-policy:'; docker rm -f hrbot-ui >/dev/null` prints 2 (a `GET` that is 200 and carries the policy header); `grep -Ec '^\| A-106 .*\| verified \|' specs/003-ask-ui/verification.md` prints 1
- [ ] T014 [US2] Check sign-in and assignment on the Azure deployment and record the results in specs/003-ask-ui/verification.md (FR-003, FR-004, FR-015, SC-005, SC-011) {opus/high}
  - objective: the assumptions A-101 to A-105 and A-110 are confirmed or their fallback is put to the owner, and FR-015 is shown by SC-011; this is the check that spec assumption A-004 asked for
  - plan: owner: after the pull request with T001 to T013 is merged and its deploy and smoke check passed (D-048), and with the owner in the session; the records are written on branch `feat/003-ask-ui-page`. owner: `az account show --query name -o tsv` prints the lab subscription's name. owner: run `scripts/bootstrap.sh` (the new step), then the deploy workflow's smoke check again (A-103). owner: in a browser open the app's address: V1 the page loads, goes to Entra ID and returns to `/`; V2 and V3 a question is answered (the principal reached the app and no 403); V4 `curl` of `POST /v1/ask` without a token prints 401 and `az account get-access-token` plus `curl` still answers 200. owner: `az ad sp show --id <app id> --query appRoleAssignmentRequired -o tsv` prints `true` (SC-011a). owner: an account that is not assigned is refused at sign-in (SC-011b); if no second account exists, the row's status is `not available` with the result `no second account`; the owner's own sign-in does not count, because the setting does not apply to a Global Administrator. owner: "Sign out" is followed and where the browser lands is recorded (A-110). Record each of V1 to V4, SC-011a, SC-011b, A-101 to A-105 and A-110 with date and result, and no id, host name or account name. A failed check: stop, name the fallback (F1 to F4, or the A-103 fallback of research.md R-04), ask the owner, and record the decision with `stf_capture_decision` before any change
  - tests: `grep -Ec '^\| V[1-4] .*\| verified \|' specs/003-ask-ui/verification.md` prints 4 and `grep -Ec '^\| SC-011a .*\| verified \|' specs/003-ask-ui/verification.md` prints 1 and `grep -Ec '^\| SC-011b .*\| (verified|not available) \|' specs/003-ask-ui/verification.md` prints 1 and `grep -Ec '^\| (A-10[1-5]|A-110) .*\| open \|' specs/003-ask-ui/verification.md` prints 0; or the task is `blocked` with the failed check and the fallback named; `grep -Ec '[0-9a-f]{8}-[0-9a-f]{4}-' specs/003-ask-ui/verification.md` prints 0

## Phase 5: US3 Refusals and errors

- [ ] T015 [US3] Write browser tests for refusals and errors in tests/ui/test_refusals_errors.py (FR-006, FR-007, SC-002) {sonnet/medium}
  - objective: fix the message for every refusal code and every failure, and that no raw body is shown
  - plan: `ui` tests: an off-topic question on the stub shows the `off_topic` message and no citation; with `page.route`, one test per code `injection`, `content_filter`, `content_filter_error` and an unknown code (generic message); `403`, `422`, `503`, `500` and an aborted request each show their message, with the `X-Request-ID` of the response when there is one; the JSON body and the word `detail` never appear; an error is in an element with `role="alert"`; the form is usable again after each
  - tests: `make test-ui` fails on the new tests only
- [ ] T016 [US3] Implement the refusal and error messages in src/hrbot/ui/static/app.js and index.html (FR-006, FR-007) {sonnet/medium}
  - objective: US3 works: a refusal is a plain message without citations, and a failure says what the user can do
  - plan: plan.md § The page (Answer, Errors): a constant map from refusal code to message with a generic fallback; a constant map from status to message; read `X-Request-ID` from the response headers; a network failure has its own message; nothing from the body is shown
  - tests: `make test-ui` passes; `make ui-check` prints `check-ui: ok`

## Phase 6: US4 Mode and trace

- [ ] T017 [US4] Write browser tests for the mode choice and the trace in tests/ui/test_mode_trace.py (FR-008, FR-009, FR-011, SC-003, SC-007) {sonnet/medium}
  - objective: fix what is sent for each mode and switch position, and what the trace shows
  - plan: `ui` tests: `rag` is selected on load; with `agentic` and the switch on, the recorded body has `mode: "agentic"` and `debug: true`, and the page lists the steps (kind, sub-query, tool name, tool arguments, redacted tool result, chunk ids, tokens, model) and the latency (SC-007, D-050); with the switch off the body has `debug: false` and no trace region exists, also when a mocked response carries a trace; a mocked trace whose sub-query, tool arguments and tool result hold `<script>` text shows them as text
  - tests: `make test-ui` fails on the new tests only
- [ ] T018 [US4] Implement the mode choice and the trace view in src/hrbot/ui/static/index.html, app.js and app.css (FR-008, FR-009, FR-011) {sonnet/medium}
  - objective: US4 works: a reader can switch to agentic and see the steps of the answer, tool arguments and redacted tool result included (D-042, D-050)
  - plan: plan.md § The page (Form, Trace): radio buttons with `rag` checked, a labelled checkbox "Show the steps"; the trace as a list under the answer, built with `createElement` and `textContent`; tool arguments shown as `JSON.stringify` text and the redacted tool result as text
  - tests: `make test-ui` passes; `make ui-check` prints `check-ui: ok`

## Phase 7: US5 Follow-up

- [ ] T019 [US5] Write browser tests for follow-up questions in tests/ui/test_followup.py (FR-010, SC-012) {sonnet/medium}
  - objective: fix that a follow-up continues the conversation and that it can be dropped
  - plan: `ui` tests: the first recorded body has no `conversation_id`; the second has the `conversation_id` of the first response; a refused answer keeps the held id; "New conversation" clears the shown turns, and the next body has no `conversation_id`; a reload starts empty; `sessionStorage` and `localStorage` hold no conversation data
  - tests: `make test-ui` fails on the new tests only
- [ ] T020 [US5] Implement the conversation state and the new-conversation control in src/hrbot/ui/static/app.js and index.html (FR-010, NFR-006) {sonnet/medium}
  - objective: US5 works, and the conversation lives in the page's memory only
  - plan: plan.md § The page (Request, State): a variable for `conversation_id` set from each 200 response; the "New conversation" button resets it, empties the list and moves focus to the question
  - tests: `make test-ui` passes; `make ui-check` prints `check-ui: ok`

## Phase 8: US6 A reader can check it

- [ ] T021 [US6] Write the accessibility and keyboard tests in tests/ui/test_accessibility.py (FR-014, SC-010) {sonnet/medium}
  - objective: an automated check and a keyboard-only run guard the page's accessibility
  - plan: `ui` tests: run axe through axe-playwright-python on three states (empty, answered with the trace shown, error) and fail on a finding whose impact is `serious` or `critical`; record in verification.md the impact values seen in a real result (A-109) and whether axe ran under the page's content security policy (A-107), and settle both rows; if it cannot run, use a vendored axe.min.js under tests/ui/vendor with its version and SHA-256 in a README there, and say so in verification.md; keyboard only (test names contain `keyboard`): Tab reaches the controls in the order question, the mode group (one Tab stop, focus on the checked button `rag`), "Show the steps", Send, New conversation; an arrow key moves from `rag` to `agentic` and selects it; Enter on Send asks, the answer is announced in the `role="log"` region, focus returns to the question; every control has an accessible name
  - tests: `uv run pytest tests/ui/test_accessibility.py -m ui -q -k 'not keyboard'` runs the three axe tests, and each `serious` or `critical` finding they report is a line under the heading `## axe findings` of verification.md (or the one line `none`): `grep -c '^## axe findings' specs/003-ask-ui/verification.md` prints 1; the keyboard tests are seen to fail or pass, and each failure is listed under the same heading
- [ ] T022 [US6] Fix the accessibility findings in src/hrbot/ui/static/index.html, app.js and app.css (FR-014, SC-010) {sonnet/medium}
  - objective: SC-010 holds: no serious or critical finding
  - plan: fix each finding listed under `## axe findings` by T021 (labels, roles, contrast, focus order, live regions); no test is weakened; if the list is `none`, record that and change nothing
  - tests: `make test-ui` passes; `make ui-check` prints `check-ui: ok`
- [ ] T023 [US6] Write docs/06-ask-ui.md and update README.md, docs/00-architecture.md and docs/doctest.yaml (FR-016, SC-009) {sonnet/high}
  - objective: a reader can run the page, and understands the sign-in, the hosting choice and each browser-side control with its test
  - plan: chapter sections: run it locally (`make run`, then the address), what the page does, how sign-in works (the flow of plan.md, the session route, why no token is in the page), the accepted warning about the implicit flow with D-040 and its alternatives, who may sign in and the rollback command, the order on Azure (merge and deploy, then the bootstrap step, D-048), the fetch-site allow-list and why `same-site` is refused (D-049), hosting on the same origin, the controls table of plan.md § Security controls with the test for each, the limits (what axe does not find, sign-in is not automated), how to run the tests (`make test-ui`, `make ui-check`); README: a row in the stage table and the bootstrap step in the owner's list; architecture: the page in the diagram; doctest.yaml: `make ui-check` and `uv run pytest tests/unit/test_ui_routes.py -q` with their expect patterns, not `make test-ui` (it needs a browser download); state only what verification.md and this session's command output show; no id, host name or tenant value
  - tests: `make doccheck` exits 0; `grep -c '06-ask-ui.md' README.md` prints at least 1; `grep -c 'ui-check' docs/doctest.yaml` prints at least 1

## Phase 9: Polish

- [ ] T025 Run every gate and review the change set of the second pull request (NFR-001, NFR-002, NFR-003, NFR-004, NFR-005, NFR-007, SC-009) {fable/high}
  - objective: the second pull request merges only when every gate passes in one session and the change set holds nothing it should not
  - plan: on branch `feat/003-ask-ui-page`, before the pull request is opened: run `uv run pytest -q`, `make test-ui`, `make ui-check`, `uv run ruff check --no-cache .`, `uv run mypy`, `make doccheck`, `make gitleaks`, `bash scripts/check_workflows.sh`, `uv run pytest tests/iac -q`; review the diff against main: no secret, id, host name or tenant value; `AskRequest`, `AskResponse` and `/healthz` unchanged; no new Azure resource, identity or role; no CORS header; the dev dependencies are not in the image; the size line of `make ui-check` is the figure in the chapter; set A-108 to `accepted` (no listed price on the pages read); every row of verification.md except SC-006 is settled; findings go to verification.md, and a finding that needs a code change reopens its task
  - tests: every command above exits 0 in this session; `grep -c '| open |' specs/003-ask-ui/verification.md` prints 1 and `grep -c '^| SC-006 .*| open |' specs/003-ask-ui/verification.md` prints 1
- [ ] T024 Record the owner's sign-in check on the Azure deployment in specs/003-ask-ui/verification.md (FR-003, SC-005, SC-006) {sonnet/medium}
  - objective: SC-006 is shown on the finished page, not only on the skeleton of T014, and its record reaches main in a pull request of its own
  - plan: owner: after the pull request of branch `feat/003-ask-ui-page` is merged and deployed, with the owner in the session, on branch `docs/003-ask-ui-verified`: sign in from a browser, ask one question in `rag` and one in `agentic` with the steps shown, and see an answer with citations for each; `curl -s -o /dev/null -w '%{http_code}'` on `POST /v1/ask` without a token prints 401; the deploy workflow's smoke check passed; set the SC-006 row to `verified` with date and result, and no id, host name or account name; the branch changes only verification.md and `.stf/export/`
  - tests: `grep -Ec '^\| SC-006 .*\| verified \|' specs/003-ask-ui/verification.md` prints 1; `grep -c '| open |' specs/003-ask-ui/verification.md` prints 0; `grep -Ec '[0-9a-f]{8}-[0-9a-f]{4}-' specs/003-ask-ui/verification.md` prints 0; `git diff --name-only main... | grep -vc -e '^specs/003-ask-ui/verification.md$' -e '^\.stf/export/'` prints 0
