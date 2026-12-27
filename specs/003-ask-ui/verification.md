# Verification: Ask UI

> seq: 003 · ask-ui · facts found during the tasks. plan.md and research.md are frozen; what a task
> finds is written here. No id, host name, tenant value or account name is written in this file.

## Status of the checks and assumptions

Status values: `open`, `verified`, `accepted`, `failed`, `not available`. The result cell of an open
row says what is to be shown; a settled row says what was seen.

| id | task | status | date | source | result |
|---|---|---|---|---|---|
| A-101 | T014 | open | | research.md R-03 | to show: `/.auth/login/aad` opens while the action is `Return401`, and an excluded path is served without a session |
| A-102 | T014 | open | | research.md R-03 | to show: a session from an ID-token sign-in passes `allowedApplications` and gives the app an object id claim |
| A-103 | T014 | open | | research.md R-04 | to show: the default app role is enough for the deploy identity's app-only token when assignment is required |
| A-104 | T014 | open | | research.md R-04 | to show: the owner may assign app roles on this service principal |
| A-105 | T014 | open | | research.md R-04 | to show: admin consent for sign-in can be given, or is not needed |
| A-106 | T013 | verified | 2026-12-26 | research.md R-02 | T013: the image built from the wheel (`docker build`, run read-only with no capabilities) answered `GET /` with `200` and the content security policy, and `GET /ui/app.js` and `/ui/app.css` with `200`. No change to `pyproject.toml` was needed |
| A-107 | T002, T021 | open | | research.md R-07 | T002, 2026-12-26: `uv run python -m playwright install chromium` (playwright 1.66.1, run locally without `--with-deps`, which needs root) downloaded three builds: Chromium, Chrome Headless Shell and ffmpeg. No Firefox and no WebKit build was downloaded. The browser test ran headless with them. Still to show (T021): axe runs under the page's content security policy |
| A-108 | T025 | open | | research.md R-08 | to show: the Entra ID changes have no cost |
| A-109 | T021 | open | | research.md R-07 | to show: axe reports an impact of `minor`, `moderate`, `serious` or `critical` |
| A-110 | T014 | open | | research.md R-03 | to show: after `/.auth/logout` the user can reach `/` again |
| V1 | T014 | open | | research.md R-03 | to show: the page loads, goes to Entra ID and returns to `/` |
| V2 | T014 | open | | research.md R-03 | to show: a browser request with the session cookie reaches the app with an object id claim |
| V3 | T014 | open | | research.md R-03 | to show: `allowedApplications` does not answer `403` to the session-cookie request |
| V4 | T014 | open | | research.md R-03 | to show: `POST /v1/ask` without a token is `401`; with a token from the Azure CLI it is `200` |
| SC-006 | T024 | open | | spec.md SC-006 | to show: the owner signs in, asks once in each mode and sees an answer with citations |
| SC-011a | T014 | open | | spec.md SC-011 | to show: the assignment setting reads back `true` |
| SC-011b | T014 | open | | spec.md SC-011 | to show: a sign-in by an account that is not assigned is refused |

## Notes

- 2026-12-26, second analysis G-07: plan.md § Phases lists the fixture server under phase 2, and
  research.md R-07 lists the mocked error cases without `403` and `500`. tasks.md is right in both
  cases: T002 builds the fixture server in Phase 1, and T015 covers `403` and `500`.
