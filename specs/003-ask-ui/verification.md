# Verification: Ask UI

> seq: 003 · ask-ui · facts found during the tasks. plan.md and research.md are frozen; what a task
> finds is written here. No id, host name, tenant value or account name is written in this file.

## Status of the checks and assumptions

Status values: `open`, `verified`, `accepted`, `failed`, `not available`. The result cell of an open
row says what is to be shown; a settled row says what was seen.

| id | task | status | date | source | result |
|---|---|---|---|---|---|
| A-101 | T014 | verified | 2026-12-27 | research.md R-03 | T014: with the action `Return401`, `GET /.auth/login/aad` answered `302` to the Entra ID authorize endpoint; without a session `GET /` and `GET /ui/app.js` answered `200`, and `GET /v1/session` and `POST /v1/ask` answered `401` |
| A-102 | T014 | verified | 2026-12-31 | research.md R-03 | T014: with the session from the browser sign-in, `GET /v1/session` answered `204` from the app (the app's log has the line), so the session passed `allowedApplications` and the app read a principal; a `POST /v1/ask` sent from the page's console with a `Referer` answered `200`. See the note of 2026-12-31 for the `403` without a `Referer` |
| A-103 | T014 | open | | research.md R-04 | to show: the default app role is enough for the deploy identity's app-only token when assignment is required |
| A-104 | T014 | verified | 2026-12-27 | research.md R-04 | T014: the owner ran the bootstrap step; it assigned the default app role to the owner and to the deploy identity, and a read of the assignments lists one user and one service principal |
| A-105 | T014 | verified | 2026-12-31 | research.md R-04 | T014: at the owner's first sign-in Entra ID showed a consent prompt ("Permissions requested"); the owner gave it and the sign-in completed. No admin consent step was needed |
| A-106 | T013 | verified | 2026-12-26 | research.md R-02 | T013: the image built from the wheel (`docker build`, run read-only with no capabilities) answered `GET /` with `200` and the content security policy, and `GET /ui/app.js` and `/ui/app.css` with `200`. No change to `pyproject.toml` was needed |
| A-107 | T002, T021 | open | | research.md R-07 | T002, 2026-12-26: `uv run python -m playwright install chromium` (playwright 1.66.1, run locally without `--with-deps`, which needs root) downloaded three builds: Chromium, Chrome Headless Shell and ffmpeg. No Firefox and no WebKit build was downloaded. The browser test ran headless with them. Still to show (T021): axe runs under the page's content security policy |
| A-108 | T025 | open | | research.md R-08 | to show: the Entra ID changes have no cost |
| A-109 | T021 | open | | research.md R-07 | to show: axe reports an impact of `minor`, `moderate`, `serious` or `critical` |
| A-110 | T014 | verified | 2026-12-31 | research.md R-03 | T014: "Sign out" goes to the Entra ID account picker and then to the platform's page "You have been signed out". Opening `/` again shows the page with "You are not signed in" and the "Sign in" link, with the form disabled |
| V1 | T014 | verified | 2026-12-31 | research.md R-03 | T014: the owner opened `/` in a private window; the page went to Entra ID and returned to `/` with the form enabled and "Sign out" shown |
| V2 | T014 | verified | 2026-12-31 | research.md R-03 | T014: the browser's `GET /v1/session` with the session cookie reached the app and answered `204`, which the app gives only when it reads an object id for the caller |
| V3 | T014 | verified | 2026-12-31 | research.md R-03 | T014: `allowedApplications` did not refuse the session-cookie request: `GET /v1/session` answered `204`, and `POST /v1/ask` with a `Referer` answered `200`. The `403` first seen on `POST /v1/ask` came from the platform's forgery check, not from `allowedApplications` (note of 2026-12-31), so fallback F2 does not apply |
| V4 | T014 | verified | 2026-12-27 | research.md R-03 | T014: `POST /v1/ask` without a token answered `401`; with a token from the Azure CLI it answered `200` with an answer and 1 citation, after assignment was set to required. With the header `Sec-Fetch-Site: cross-site` the same request answered `403` |
| SC-006 | T024 | open | | spec.md SC-006 | to show: the owner signs in, asks once in each mode and sees an answer with citations |
| SC-011a | T014 | verified | 2026-12-27 | spec.md SC-011 | T014: `az ad sp show --query appRoleAssignmentRequired` printed `true` after the bootstrap step; the app registration has ID-token issuance on, one redirect URI and no password credential |
| SC-011b | T014 | verified | 2026-12-31 | spec.md SC-011 | T014: the owner signed in with a second account of the tenant that is not assigned; Entra ID refused it with `AADSTS50105`. An account from outside the tenant was refused earlier with `AADSTS50020`, which is not the assignment check |

## Notes

- 2026-12-26, second analysis G-07: plan.md § Phases lists the fixture server under phase 2, and
  research.md R-07 lists the mocked error cases without `403` and `500`. tasks.md is right in both
  cases: T002 builds the fixture server in Phase 1, and T015 covers `403` and `500`.
- 2026-12-31, T014, finding: on the Azure deployment the page could sign in but not ask. The platform's
  authentication layer answered `403` to the page's `POST /v1/ask` (its own log line, status 403; the
  app logged nothing). The app sets `Referrer-Policy: no-referrer`, so the browser sent no `Referer`.
  App Service authentication, which Container Apps uses, rejects a `POST` that is authenticated by the
  session cookie and comes from a browser when the `Origin` or `Referer` header is missing or not
  approved (learn.microsoft.com/en-us/azure/app-service/overview-authentication-authorization,
  "Mitigation of cross-site request forgery"). Shown by the owner in the page's console: the same
  `fetch` answered `403` as the page sends it and `200` with `referrerPolicy: 'same-origin'`. The same
  request with a bearer token and no cookie is not affected (V4). No fallback F1 to F4 covers this; the
  change is the owner's decision.
- 2026-12-31, decision D-051 (owner): the page's `POST /v1/ask` is sent with `referrerPolicy:
  "same-origin"`; the header `Referrer-Policy: no-referrer` stays. A browser test pins the `Referer`.
  A-103 stays open until the deploy that carries this change runs its smoke check with the deploy
  identity, now that assignment is required; T014 stays in progress until then.
