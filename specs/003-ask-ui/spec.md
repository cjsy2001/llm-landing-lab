# Ask UI: a web page for employees to ask the HR assistant

> seq: 003 · ask-ui · status: clarified · 2026-12-26 · amended the same day after the first analysis
> (`analysis/cross-artifact-analysis-2026-12-26.md`, findings F-04, F-05, F-07, F-08, F-09, F-13)

## Overview

**Problem.** The HR assistant of spec 001 has no user interface. The only way to ask a question is `curl`
with a token from the Azure CLI (`docs/02-hardening.md`), and the built-in authentication of the container
app accepts tokens from two client applications only: the Azure CLI and the deploy identity
(`infra/app/main.tf`). An employee with a browser cannot use it, and a reader of the lab cannot see an
answer, its citations, a refusal or the step trace without reading JSON.

**Who it is for.** An employee who asks an HR question in a browser, and a reader of the lab who wants to
see how a browser front end is added to a protected LLM API without weakening it.

**What "portfolio-ready" means here.** A signed-in employee asks a question on one page and reads the
answer with its citations. A refusal is shown as a plain message. The page can switch between `rag` and
`agentic` and show the step trace. The security work is visible and tested: browser sign-in with Microsoft
Entra ID, no token or secret in the repository or in browser storage beyond what the chosen sign-in needs,
model output and passages rendered as text, a content security policy, and the same gates as spec 001
(gitleaks, scanners, CI) still green. The API contract of spec 001 does not change for its existing
callers.

## User Scenarios

- **US1 Ask and read (P1).** Given a signed-in employee on the page, when they type a question and send
  it, then the page shows the answer and, under it, each citation with its document id and snippet.
  Demonstrable alone on a local run with the stub provider, where no sign-in is needed.
- **US2 Sign in (P1).** Given an employee who is not signed in, when they open the page on the Azure
  deployment, then they are sent to Microsoft Entra ID, and after sign-in the page works for them. A
  request to `POST /v1/ask` without a valid sign-in still gets `401`. Demonstrable alone: a browser test
  or a `curl` without a token against the deployment.
- **US3 Refusals and errors (P1).** Given a question that a guardrail refuses, when the answer comes back
  with `refused: true`, then the page shows a message for that refusal code and no citations. Given a
  `401`, a `422` or a `503`, the page shows a message that says what the user can do, and never a stack
  trace or raw JSON. Demonstrable alone on the stub with an off-topic question.
- **US4 Mode and trace (P2).** Given the page, when the employee picks `agentic` and turns the trace on,
  then the request is sent with `mode: agentic` and `debug: true`, and the page lists the steps (kind,
  sub-query, tool name, tool arguments, redacted tool result, chunk ids, tokens, model) and the latency. Demonstrable alone on the stub.
- **US5 Follow-up (P2).** Given an answered question, when the employee asks a follow-up, then the page
  sends the same `conversation_id`, and a "new conversation" control starts a new one. Demonstrable alone
  on the stub.
- **US6 A reader can check it (P3).** Given the repository, when a reader runs the documented commands,
  then the page is served locally, the page tests pass, and a chapter explains the sign-in, the hosting
  choice and the browser-side security controls.

## Functional Requirements

- **FR-001** The page MUST send a question to `POST /v1/ask` with the fields of the existing request
  (`question`, `conversation_id`, `mode`, `debug`) and no other field, and MUST show `answer` and every
  entry of `citations` (document id and snippet).
- **FR-002** The page MUST refuse to send an empty question or one longer than 2000 characters, the limit
  of the API, and MUST say why.
- **FR-003** On the Azure deployment an employee MUST be able to sign in with Microsoft Entra ID from the
  browser, and the API MUST receive the caller's identity as it does today (the `X-MS-CLIENT-PRINCIPAL`
  header of the built-in authentication). The sign-in is the built-in authentication of the container
  app with a server-side session and no client secret; the page's script never holds a token (D-040).
- **FR-004** A request to `POST /v1/ask` without a valid sign-in MUST still get `401`, and the two existing
  callers (a token from the Azure CLI and the deploy identity's smoke check) MUST keep working.
- **FR-005** The page MUST be served over HTTPS by the existing container app, on the same origin as
  `POST /v1/ask` (D-039), and its deployment MUST be code in this repository.
- **FR-006** The page MUST show one fixed message per refusal code (`injection`, `off_topic`,
  `content_filter`, `content_filter_error`) when `refused` is true, and MUST show no citations then.
- **FR-007** The page MUST show a message for `401` (sign in again), `403` (this account or this request
  is not allowed), `422` (the question is not valid), `503` (the assistant is not available, try later),
  any other failure status and a network failure, and MUST show the
  `X-Request-ID` of a failed request so that it can be found in the logs.
- **FR-008** The page MUST offer the choice between `rag` and `agentic`, with `rag` as the default.
- **FR-009** The page MUST offer a trace switch that sends `debug: true` and then shows the steps of the
  returned trace (kind, sub-query, tool name, tool arguments, redacted tool result, chunk ids, tokens,
  model) and its latency (D-050); with the switch off, no trace is requested or shown.
- **FR-010** The page MUST keep the `conversation_id` of the last answer for follow-up questions, and MUST
  offer a control that drops it and clears the shown conversation.
- **FR-011** The page MUST render the answer, the snippets, the trace and every other value from the API
  as text. No value from the API may be inserted as HTML, used as a URL without a check, or evaluated.
- **FR-012** Every response that serves the page MUST carry a content security policy that allows scripts
  and styles from the page's own origin only (no inline script, no `eval`), names the hosts the page may
  connect to, and forbids framing; and MUST carry `X-Content-Type-Options: nosniff` and a
  `Referrer-Policy`.
- **FR-013** The page MUST NOT load a script, style or font from a third-party host at run time. Any
  library it needs is a file in the repository with its version and hash recorded.
- **FR-014** The page MUST be usable with a keyboard alone, MUST label its controls, and MUST announce a
  new answer or error to a screen reader.
- **FR-015** Only users (or a group) assigned to the application in Microsoft Entra ID MUST be able to
  sign in (D-041). The restriction MUST be enforced by the platform, not by the page.
- **FR-016** The documentation MUST gain a chapter on the page: how to run it locally, how sign-in works,
  where it is hosted, the browser-side controls and how each is tested.
- **FR-017** The app MUST offer a route, `GET /v1/session`, that tells the page whether the caller is
  signed in: `204` when signed in, `401` when not. It MUST return no data about the caller (D-044).
- **FR-018** `POST /v1/ask` MUST answer `403` to a request whose `Sec-Fetch-Site` header has a value other
  than `same-origin` or `none`, MUST accept a body only with a JSON content type, and no response of the
  app may carry a CORS header. A request without the `Sec-Fetch-Site` header MUST be handled as before
  (D-049).

## Non-Functional Requirements

- **NFR-001 Security.** No secret, token, tenant id, subscription id or host name in the repository, the
  page's source, the docs or the plane. Sign-in adds no client secret unless the plan shows that the
  chosen method needs one, and then it lives in Key Vault or in the platform's own secret store. Tokens
  are never written to `localStorage`. Gates fail closed. The rules of `.claude/rules/security.md` hold.
- **NFR-002 Least privilege.** A new identity or app registration gets only what sign-in needs. No role
  at subscription scope. The API accepts no new client application beyond the page's.
- **NFR-003 Cost.** The plan states what an idle month costs with the page added. The target is no
  increase over spec 001; any increase is stated with its reason before deployment.
- **NFR-004 Compatibility.** `POST /v1/ask` and `/healthz` keep their request and response contract for
  the existing callers (a bearer token, no `Sec-Fetch-Site` header). The additions are the route of
  FR-017 and the `403` of FR-018, which only a browser request from another origin can get. The
  eval, the series of spec 002 and the tags `stage-1` to `stage-3` are not affected.
- **NFR-005 CI stays offline.** Page tests in CI run against a local server with the stub provider. No CI
  job signs in to Entra ID as a person or calls Azure OpenAI.
- **NFR-006 Privacy.** The page sends the question to the API only. It has no analytics, no third-party
  request and no logging of questions or answers in the browser beyond the visible conversation.
- **NFR-007 Size.** The page works without a build step that needs a network at deploy time beyond what
  CI already uses, and the plan states its total transfer size.

## Success Criteria

- **SC-001** On a local run with the stub provider, a browser test asks a question and finds the answer
  text and at least one citation on the page; an empty question and one of 2001 characters are not
  sent, and the page says why; the test command exits 0.
- **SC-002** A browser test with an off-topic question finds the `off_topic` message and no citation; a
  test with a stubbed `503` finds the "not available" message and the request id.
- **SC-003** A test serves an answer and a snippet that contain `<script>` and `<img onerror=…>` text and
  finds them on the page as text, with no element created and no script run; the test exits 0.
- **SC-004** A command checks the response headers of the page: the content security policy has no
  `unsafe-inline` and no `unsafe-eval` for scripts, `frame-ancestors 'none'` (or the header that forbids
  framing), `X-Content-Type-Options: nosniff` and a `Referrer-Policy`; it exits 0.
- **SC-005** Against the Azure deployment, `curl -s -o /dev/null -w '%{http_code}'` on `POST /v1/ask`
  without a token prints `401`, and the existing smoke check of the deploy workflow passes.
- **SC-006** On the Azure deployment, the owner signs in from a browser, asks one question in each mode
  and sees an answer with citations; the result is recorded in `verification.md` with the date and no id
  or host name.
- **SC-007** A test finds `rag` selected when the page loads. A test with `mode: agentic` and the trace on
  finds the list of steps and the latency on the page; with the trace off the request body has
  `debug: false` and no trace is shown.
- **SC-008** A scan of the page's files finds no request to a third-party host and no `innerHTML`,
  `document.write` or `eval` on API values; the scan command exits 0.
- **SC-009** `make doccheck`, `uv run pytest -q`, `make gitleaks` and `bash scripts/check_workflows.sh`
  exit 0, and those commands of the new chapter that end by themselves and need no network, browser
  download or Azure are in `docs/doctest.yaml`.
- **SC-010** An automated accessibility check of the page reports no serious or critical finding; the
  command exits 0.
- **SC-011** On the Azure deployment, with the owner: (a) the assignment setting of the application reads
  back as `true` (`az ad sp show --id <app id> --query appRoleAssignmentRequired`), and (b) a sign-in by
  an account that is not assigned is refused, or the record says that no second account was available.
  Both are recorded in `verification.md` with the date and no id or account name. The owner's own
  sign-in does not count for (b): the setting does not apply to a Global Administrator.
- **SC-012** A browser test asks twice and finds the `conversation_id` of the first answer in the second
  request; after "new conversation" the next request has none and the shown turns are gone; the test
  command exits 0.

## Key Entities

- **AskRequest / AskResponse** (unchanged, `src/hrbot/api/app.py`): `question`, `conversation_id`, `mode`,
  `debug`; `answer`, `citations` (document id, chunk id, snippet), `conversation_id`, `refused`,
  `refusal_code`, `trace`.
- **Trace** (unchanged, `src/hrbot/telemetry/trace.py`): request id, mode, latency, steps (kind,
  sub-query, chunk ids, tool (name, arguments, redacted result), tokens, model), refusal (code, stage).
- **Conversation on the page**: the `conversation_id` and the turns shown, held in memory of the page
  only.

## Out of Scope

- Any change to retrieval, the agent loop, prompts, guardrails or the eval.
- Streaming answers, file upload, voice, and editing or deleting past turns.
- A conversation history that survives a page reload, or one stored on a server.
- Showing the full source document behind a citation; the page shows the snippet the API returns.
- Admin views, feedback buttons, analytics and usage dashboards.
- A custom domain and a private network.
- Languages other than English, and a mobile app.

## Assumptions

- **A-001** The API of spec 001 is deployed and its built-in authentication is as in `infra/app/main.tf`:
  `Return401`, `/healthz` excluded, two allowed client applications.
- **A-002** The page is plain HTML, CSS and JavaScript without a front-end framework. The plan confirms
  this or names the smallest alternative and why.
- **A-003** Browser tests can run headless in CI against a local server; the plan picks the tool and
  cites its docs.
- **A-004** The built-in authentication of Container Apps can serve a browser sign-in for the same app
  that takes bearer tokens today. The plan verifies this against the docs before it is relied on.
- **A-005** Decided at clarify (D-042): the trace switch is offered to every signed-in user. Checked by
  the plan (research.md R-01): the trace holds chunk ids, a redacted sub-query and token counts, no
  passage text and no data about another person. A tool step can hold the caller's own leave balance
  in redacted form, and the page shows it to that caller (D-050).
- **A-006** One page is enough: no router and no second view.
- **A-007** The owner's account in the lab tenant can create or change the app registration that sign-in
  needs.
- **A-008** The restriction of D-041 can be set without breaking the two existing callers of FR-004. The
  pages read at clarify do not name the setting; the plan finds it, cites it, and verifies the callers.
- **A-009** Without a client secret the built-in authentication uses the ID-token implicit flow, which the
  docs advise against where it can be avoided. It is accepted here (D-040) because the app needs only the
  caller's identity. If the plan's verification of A-004 fails, D-040 is reopened.

## Open Questions

All three were answered at clarify on 2026-12-26; see Clarifications.

- **Q-001** Where is the page hosted? Answered: the existing container app, same origin as the API
  (D-039).
- **Q-002** How does the browser sign in? Answered: the built-in authentication of the container app
  with a server-side session and no client secret (D-040).
- **Q-003** Who may sign in? Answered: only users assigned to the application (D-041).

## Clarifications

### Session 2026-12-26

Docs read for the options (2026-12-26): `https://learn.microsoft.com/en-us/azure/container-apps/authentication`,
`https://learn.microsoft.com/en-us/azure/container-apps/authentication-entra`,
`https://learn.microsoft.com/en-us/azure/static-web-apps/plans`.

- Q: Where is the page hosted (Q-001)? → A: Served by the existing container app, on the same origin as
  the API. Rejected: Static Web Apps Free plan (ALT-046), Blob static website (ALT-047). D-039.
  (source: user)
- Q: How does the browser sign in (Q-002)? → A: The built-in authentication of the container app,
  server-directed with a session cookie, without a client secret. The docs' advice against the implicit
  flow is accepted and recorded. Rejected: built-in authentication with a client secret (ALT-048), a
  sign-in library in the page (ALT-049). D-040. (source: user)
- Q: Who may sign in (Q-003)? → A: Only users assigned to the application. Rejected: every user of the
  tenant (ALT-050). D-041. (source: user)
- Q: Who may switch the trace on (A-005)? → A: Every signed-in user. Rejected: local runs only
  (ALT-051), an app role checked by the API (ALT-052). D-042. (source: user)

### Session 2026-12-26, after the first analysis

The first analysis (`analysis/cross-artifact-analysis-2026-12-26.md`, health 72) left three choices to
the owner. FR-017, FR-018, SC-011 and SC-012 were added and FR-007, FR-009, NFR-004, SC-001, SC-007,
SC-009 and A-005 reworded in the same session; no id was renumbered.

- Q: Does the owner run the bootstrap step before or after the auth change is merged (F-01)? → A: After:
  the pull request merges and deploys first. Rejected: bootstrap first (ALT-054). D-048. (source: user)
- Q: How strict is the `Sec-Fetch-Site` check on `POST /v1/ask` (F-03)? → A: An allow-list: only
  `same-origin`, `none` or no header pass. Rejected: refuse `cross-site` only (ALT-055). D-049, which
  supersedes D-045. (source: user)
- Q: Does the trace view show tool arguments and the redacted tool result (F-04)? → A: Yes, as text.
  Rejected: the tool name only (ALT-056). D-050. (source: user)
