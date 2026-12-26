# Research: Ask UI

> seq: 003 · ask-ui · phase: plan · 2026-12-26 · inputs: spec.md, D-039 (hosting), D-040 (sign-in),
> D-041 (assigned users), D-042 (trace for every signed-in user)
>
> Facts come from this repository's code (read on 2026-12-26 at commit 88d02ff), or from a cited page read on
> 2026-12-26. A quote is the page's own text. What a page does not state is listed under Assumptions with
> the task that checks it. Nothing here was run against Azure.
>
> Amended on 2026-12-26 after the first analysis (`analysis/cross-artifact-analysis-2026-12-26.md`):
> R-01 (D-050), R-03 (sign-out, A-110), R-04 (read-back, SC-011), R-05 (D-049), R-08 (D-048).

## R-01 What exists today <!-- Source: spec.md#Overview, spec.md#A-001 -->

**Facts (repository).**
- The app is FastAPI 0.162.2 (`pyproject.toml`), built by `create_app` in `src/hrbot/api/app.py`. It has
  two routes, `GET /healthz` and `POST /v1/ask`, and one HTTP middleware that sets `X-Request-ID`.
- With `ENV=azure` the app itself answers `401` when the `X-MS-CLIENT-PRINCIPAL` header is missing or
  cannot be parsed (`src/hrbot/api/principal.py`); the object id is read from the claim
  `http://schemas.microsoft.com/identity/claims/objectidentifier` or `oid`. With any other `ENV` the
  caller is the fixed demo principal.
- The auth config is an `azapi_resource` of type `Microsoft.App/containerApps/authConfigs@2026-07-01` in
  `infra/app/main.tf`: `unauthenticatedClientAction = "Return401"`, `excludedPaths = ["/healthz"]`,
  `allowedAudiences = ["api://<client id>"]`, `defaultAuthorizationPolicy.allowedApplications` = the
  deploy identity and the Azure CLI. `tests/iac/plan_checks.py` asserts `Return401`.
- The app registration is not in Terraform. `scripts/bootstrap.sh` (run by the owner) creates it with
  `az ad app create --sign-in-audience AzureADMyOrg`, sets the identifier URI, the scope, the Azure CLI
  pre-authorization, and creates its service principal. Its client id reaches CI as the secret
  `API_APP_CLIENT_ID`.
- The image installs the package as a wheel (`uv sync --locked --no-dev --no-editable`) and runs as UID
  10001 with a read-only root filesystem (`Dockerfile`). The container app has `min_replicas = 0`.
- `scripts/smoke.sh` runs after each deploy: `/healthz` 200, `POST /v1/ask` without a token 401, with a
  token 200 with a citation.
- CI has seven jobs behind `ci-gate` (`.github/workflows/ci.yml`). `uv run pytest -q` runs everything
  under `tests/`. `make doccheck` runs the commands of `docs/doctest.yaml`, which must need no network.
- The trace (`src/hrbot/telemetry/trace.py`) holds request id, mode, latency, steps and refusal. A step
  holds `kind`, `sub_query` (redacted), `chunk_ids`, `model`, `tokens`, and for a tool call
  `tool.name`, `tool.args` and `tool.result_redacted` (`src/hrbot/agent/loop.py` passes the result
  through `redact`). It holds no passage text. The tool result is the caller's own leave balance.

**Consequence for A-005.** The trace has no passage text and no data about another person. It can hold
the caller's own leave balance, in the redacted form. The page shows the tool name, the tool arguments
and that redacted result to the caller, as text like every other value (D-050).

## R-02 Serving the page from the app <!-- Source: spec.md#FR-005, spec.md#NFR-007, D-039 -->

**Decision.** Three files, `index.html`, `app.js` and `app.css`, live in `src/hrbot/ui/static/`. The app
serves `index.html` at `GET /` and the other two under `/ui/` with Starlette's `StaticFiles`. There is
no build step and no library.

**Facts.**
- "`app.mount("/static", StaticFiles(directory="static"), name="static")`"
  ([FastAPI static files](https://fastapi.tiangolo.com/tutorial/static-files/)).
- `StaticFiles(directory=None, packages=None, html=False, check_dir=True, follow_symlink=False)`;
  `follow_symlink` "Defaults to False" ([Starlette static files](https://www.starlette.io/staticfiles/)).

**Rationale.** Same origin (D-039), nothing to compile, the files ship in the image that is already
scanned and deployed, and the transfer size is the size of three files.

**Alternatives.** A front-end framework with a bundler (a build step, a lockfile to scan, a larger
transfer; A-002 of the spec said plain files). The FastAPI page also says "If you need to host a
frontend, use app.frontend() instead"; that API was not read, so it is not used.

## R-03 How the page and the built-in authentication fit together <!-- Source: spec.md#FR-003, spec.md#FR-004, spec.md#A-004, D-040 -->

**Facts.**
- `unauthenticatedClientAction` allows `'AllowAnonymous'`, `'RedirectToLoginPage'`, `'Return401'`,
  `'Return403'`. `excludedPaths`: "The paths for which unauthenticated flow would not be redirected to
  the login page." The description does not mention wildcards
  ([authConfigs reference](https://learn.microsoft.com/en-us/azure/templates/microsoft.app/containerapps/authconfigs)).
- Sign-in endpoint: "Microsoft identity platform | /.auth/login/aad"; "use the post_login_redirect_uri
  query string parameter (not to be confused with the Redirect URI in your identity provider
  configuration)". Sign-out: "Users can sign out by sending a GET request to the app's /.auth/logout
  endpoint." After sign-in "Container Apps adds authenticated cookie to response"
  ([Container Apps authentication](https://learn.microsoft.com/en-us/azure/container-apps/authentication)).
- The same page describes the sign-in link for an app set to "Allow Anonymous requests (no action)". It
  does not say whether `/.auth/login/aad` can be opened when the action is `Return401`.
- The identity headers are "present whether from an authenticated end user or a client application"
  (same page). "The X-MS-CLIENT-PRINCIPAL header contains the full set of available claims in
  Base64-encoded JSON", each claim with `typ` and `val`
  ([user identities](https://learn.microsoft.com/en-us/azure/app-service/configure-authentication-user-identities), an App Service page).
- "Without a client secret configured: App Service falls back to the implicit flow
  (response_type=id_token). In this flow, the ID token is returned directly in the redirect without a
  code exchange"
  ([App Service authentication overview](https://learn.microsoft.com/en-us/azure/app-service/overview-authentication-authorization)).
  "If the client secret isn't set, sign-in operations from the service use the OAuth 2.0 implicit grant
  flow, which we don't recommend"
  ([Entra provider](https://learn.microsoft.com/en-us/azure/app-service/configure-authentication-provider-aad)).
- App registration: "select **ID tokens (used for implicit and hybrid flows)**"; redirect URI
  "`<APP_URL>/.auth/login/aad/callback`"
  ([Container Apps with Entra ID](https://learn.microsoft.com/en-us/azure/container-apps/authentication-entra)).
  CLI: `--enable-id-token-issuance` "Specifies whether this web application can request an ID token
  using the OAuth 2.0 implicit flow"; `--web-redirect-uris` "Space-separated values. Specifies the URLs
  where user tokens are sent for sign-in" ([az ad app](https://learn.microsoft.com/en-us/cli/azure/ad/app)).
- `allowedApplications`: "This policy evaluates the appid or azp claim of the incoming token, which
  must be an access token." "Requests that fail these built-in checks get an HTTP 403 Forbidden
  response." "The app registration's client ID is already accepted by default" as an audience (Entra
  provider page above). The page does not say how `allowedApplications` treats a request that carries a
  session cookie from an ID-token sign-in.

**Decision.**
1. `Return401` stays. The page's own paths are added to `excludedPaths`, each one by its exact value:
   `/`, `/ui/app.js`, `/ui/app.css`. The list is built in Terraform from one local list, and a plan
   assertion compares it with the files in `src/hrbot/ui/static/`.
2. A new route `GET /v1/session` answers `204` with no body. It is not excluded, so on Azure the
   platform answers `401` without a session or token; the app does the same from the missing header.
   Locally it is always `204`.
3. On load the page calls `GET /v1/session`. On `401` it sends the browser to
   `/.auth/login/aad?post_login_redirect_uri=/`. A marker in `sessionStorage` (a flag, never a token)
   stops a second automatic redirect in the same tab; the page then shows a "Sign in" link and a
   message instead. On `403` it shows "this account may not use the assistant".
   On Azure the `204` carries the response header `X-HRBot-Auth: platform`; locally it does not. The
   header holds no data about the caller. The page shows "Sign out" when it sees the header, so a
   second tab with a valid session shows it too; the marker only stops the redirect loop.
4. `scripts/bootstrap.sh` enables ID-token issuance on the app registration and sets the web redirect
   URI to `https://<host name of the container app>/.auth/login/aad/callback`. The host name is read
   with `az` at run time and never written to a file. No client secret is created (D-040).
5. A "Sign out" link goes to `/.auth/logout`, a fixed address in the page, never a value from a
   response. Where the platform sends the browser after sign-out is not stated on the pages read
   (A-110).

**What must be checked on the deployment (A-004 of the spec), in the US2 phase, with the owner.**

| Check | If it fails |
|---|---|
| V1 `/.auth/login/aad` works with `Return401` and returns to `/` | F1 |
| V2 a browser request with the session cookie reaches the app with `X-MS-CLIENT-PRINCIPAL` holding an object id claim | F2 |
| V3 `allowedApplications` does not answer `403` to the session-cookie request | F2 |
| V4 `POST /v1/ask` without token or cookie is still `401`; the smoke check with a token still passes | stop, revert the auth change |

Fallbacks, in this order. Each one changes a recorded decision, so the task stops and the owner decides:
- **F2** add the app's own client id to `allowedApplications`, then re-check V2 and V3.
- **F1** set the action to `AllowAnonymous`. The app already answers `401` for a request without the
  principal header, so FR-004 holds, but the platform no longer rejects first. This weakens D-003 of
  spec 001 and needs a new decision.
- **F3** a client secret in the platform's secret store (ALT-048). This reopens D-040.

**Alternatives.** `RedirectToLoginPage` for everything (a `POST /v1/ask` without a token would get a
`302`, which breaks FR-004 and SC-005). Asking `/.auth/me` for the sign-in state ("If the token store is
enabled for your app, you can also call /.auth/me", an App Service page; not stated for Container Apps,
and the token store is off). A federated identity credential in place of the secret: "you can configure
an application to trust a managed identity ... which can be used instead of a client secret as a client
assertion" (Entra provider page, App Service). The Container Apps reference lists only
`clientSecretSettingName` and three certificate properties, so this is recorded as an open alternative
(ALT-053), not planned.

## R-04 Who may sign in <!-- Source: spec.md#FR-015, spec.md#A-008, D-041 -->

**Facts.**
- The setting is "Assignment required?" on the enterprise application. "Users and services attempting
  to access the application or services need to be assigned to the application, or they won't be able to
  sign-in or obtain an access token." "Be sure to grant tenant-wide admin consent to apps that require
  assignment." "If the user is a Global Administrator, user assignment requirement will not be
  applicable"
  ([restrict your app to a set of users](https://learn.microsoft.com/en-us/entra/identity-platform/howto-restrict-your-app-to-a-set-of-users)).
- `appRoleAssignmentRequired`: "Specifies whether users or other service principals need to be granted
  an app role assignment for this service principal before users can sign in or apps can get tokens.
  The default value is `false`"
  ([servicePrincipal resource](https://learn.microsoft.com/en-us/graph/api/resources/serviceprincipal)).
- Assigning: `POST /servicePrincipals/{id}/appRoleAssignedTo` with `principalId`, `resourceId`,
  `appRoleId`; least-privileged permissions "AppRoleAssignment.ReadWrite.All and Application.Read.All"
  ([grant an appRoleAssignment](https://learn.microsoft.com/en-us/graph/api/serviceprincipal-post-approleassignedto)).
- "The default AppRole ID is `00000000-0000-0000-0000-000000000000`. This role is assigned when no
  specific AppRole is defined for a service principal." Roles that may assign: "Cloud Application
  Administrator, Application Administrator, User Administrator, Owner of the service principal."
  "Group-based assignment requires Microsoft Entra ID P1 or P2 edition"
  ([assign users and groups](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/assign-user-or-group-access-portal)).
- "App roles can also be assigned to the service principal for another application, or to the service
  principal for a managed identity"
  ([add app roles](https://learn.microsoft.com/en-us/entra/identity-platform/howto-add-app-roles-in-apps)).
- `az ad sp update` has no flag for the setting; it has the generic `--set`
  ([az ad sp](https://learn.microsoft.com/en-us/cli/azure/ad/sp)).

**Decision.** `scripts/bootstrap.sh` gains a step, in this order:
1. Assign the default app role on the API's service principal to (a) the signed-in owner, (b) the
   deploy identity `id-llmlab-deploy`, (c) each object id in the optional variable
   `ASK_UI_USERS` (space-separated, given on the command line, never committed). An assignment that
   exists is skipped.
2. Only then set `appRoleAssignmentRequired=true` with `az ad sp update --id <app id> --set`.
3. Read the setting back with `az ad sp show --id <app id> --query appRoleAssignmentRequired` and print
   the value (SC-011a).
The order means the two existing callers are assigned before the restriction starts. The step prints
no object id. `--dry-run` prints the commands with placeholders, as the script does today.

**Risks, each checked in the US2 phase.**
- The deploy identity is a "service", so after the change it needs the assignment to get a token for
  `api://<client id>`. Whether the default role is enough for an app-only token is not stated
  (A-103). If the smoke check's token request fails, the step defines one app role for applications,
  assigns it to the deploy identity, and the setting is switched on again.
- The owner's account needs one of the roles above or ownership of the service principal (A-104), and
  an app that requires assignment needs tenant-wide admin consent for sign-in (A-105). If either is
  not available in the lab tenant, the fallback is **F4**: leave assignment off and list the allowed
  object ids in `defaultAuthorizationPolicy.allowedPrincipals.identities` of the auth config ("This
  policy evaluates the oid claim of the incoming token"), passed as a Terraform variable from a GitHub
  secret. That is enforced by the platform too, but by Container Apps, not by Entra ID, so it changes
  D-041 and the owner decides.
- Rollback is one command: `--set appRoleAssignmentRequired=false`. It is in the chapter.
- The owner's own sign-in does not prove the restriction, because it does not apply to a Global
  Administrator (quote above). The proof is the read-back of the setting and, when a second account
  exists, a refused sign-in by an unassigned account (SC-011).

**Alternatives.** Group assignment (needs Entra ID P1 or P2; the tenant's edition is unknown). A check
of the object id in the app (FR-015 says the platform enforces it).

## R-05 Cross-site requests now that a cookie authenticates <!-- Source: spec.md#NFR-001, spec.md#FR-004 -->

A session cookie is sent by the browser on its own, so `POST /v1/ask` becomes a target for a request
forged from another site. Bearer-token callers never had this exposure.

**Facts.**
- FastAPI: "By default, FastAPI parses a request body as JSON only when the Content-Type header
  indicates JSON"; "This behavior and configuration was added in FastAPI 0.132.0"; "Strict content-type
  checking helps protect JSON endpoints against cross-site request forgery (CSRF)"
  ([strict content type](https://fastapi.tiangolo.com/advanced/strict-content-type/)). The repository
  pins 0.162.2 and does not set `strict_content_type`.
- `Sec-Fetch-Site` values: `cross-site`, `same-origin`, `same-site`, `none`. "Forbidden request header |
  Yes (`Sec-` prefix)". "It's been available across browsers since March 2023." "The header is only
  included in requests to potentially trustworthy URLs"
  ([MDN Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site)).
- App Service authentication rejects a `POST` that is authenticated by a session cookie, comes from a
  known browser and has no approved `Origin`
  ([overview](https://learn.microsoft.com/en-us/azure/app-service/overview-authentication-authorization), "Mitigation of cross-site request forgery").
  The Container Apps pages do not state this, so it is not relied on.
- The default host of a container app is under `azurecontainerapps.io`. That name is not in the public
  suffix list: on 2026-12-26 `curl -sS https://publicsuffix.org/list/public_suffix_list.dat | grep -c
  azurecontainerapps` printed 0, while the same file lists `azurewebsites.net`. A page on any other
  container app is therefore `same-site` to this app, not `cross-site`.

**Decision.** Three layers, all in the app and all tested:
1. The JSON content type stays required (FastAPI default); a test pins it, so that a later
   `strict_content_type=False` fails CI.
2. `POST /v1/ask` answers `403` when the request has a `Sec-Fetch-Site` header whose value is not
   `same-origin` or `none`; `cross-site` and `same-site` are both refused (D-049, which supersedes
   D-045). A caller without the header (`curl`, the smoke check, the eval) is not affected, so the
   contract for existing callers does not change.
3. The app sets no CORS headers, so another origin cannot read a response or send JSON with
   credentials after a preflight.

**Alternatives.** A CSRF token in the page (state on the server, more code, and the header check
already covers browsers since 2023). `SameSite` on the session cookie (set by the platform; its value
is not stated on the pages read, and it would not stop a `same-site` page). Refusing `cross-site` only
(ALT-055): it lets a page on another container app through this layer.

## R-06 Browser-side controls <!-- Source: spec.md#FR-011, spec.md#FR-012, spec.md#FR-013, spec.md#NFR-006 -->

**Facts (MDN).** `default-src` "Serves as a fallback for the other fetch directives." `connect-src`
"Restricts the URLs which can be loaded using script interfaces." `frame-ancestors` "Specifies valid
parents that may embed a page"; "This directive is not supported in the `<meta>` element." `'self'`:
"Resources of the given type may only be loaded from the same origin as the document"
([CSP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy),
[frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors)).

**Decision.**
- Responses for `/` and `/ui/*` carry
  `Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`.
  It is a response header, because `frame-ancestors` does not work in a `<meta>` element. The policy is
  not put on `/docs` (local only, off on Azure), which loads its own assets.
- Every response of the app carries `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`.
  Page responses also carry `Cache-Control: no-cache`, so a new deploy is picked up.
- `app.js` writes API values only through `textContent` and `createElement`. It has no `innerHTML`,
  `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval` or `new Function`, sets no `href` or `src`
  from an API value, and names no host. `scripts/check_ui.py` scans the three files for these and for
  any `http://` or `https://` reference; it is standard library only.
- The page keeps the conversation in memory only. It uses `sessionStorage` for the one redirect marker
  of R-03 and nothing else; it uses no `localStorage` and no cookie of its own.

**Alternatives.** Trusted Types (not needed when no HTML sink is used; left out to keep the page
small). A sanitising library (FR-011 forbids inserting API values as HTML at all).

## R-07 Browser tests and the accessibility check <!-- Source: spec.md#SC-001, spec.md#SC-002, spec.md#SC-003, spec.md#SC-007, spec.md#SC-010, spec.md#A-003, spec.md#NFR-005 -->

**Facts.**
- "pip install pytest-playwright" (also `uv add`), then "playwright install"; "Tests are run in
  headless mode"; "By default tests will be run on chromium"
  ([Playwright for Python](https://playwright.dev/python/docs/intro)). In GitHub Actions:
  "python -m playwright install --with-deps" ([CI](https://playwright.dev/python/docs/ci)).
- The plugin gives the fixtures `page`, `context`, `browser`; `--base-url` comes from
  `pytest-base-url` ([test runners](https://playwright.dev/python/docs/test-runners)).
- `page.route("**/api/fetch_data", lambda route: route.fulfill(status=200, body=test_data))`; `fulfill`
  also takes `headers` ([network](https://playwright.dev/python/docs/network)).
- PyPI on 2026-12-26: `pytest-playwright` 0.10.0 and `playwright` 1.66.1, both `requires_python >=3.10`;
  `axe-playwright-python` 0.1.10, `requires_python >=3.11`, "Automated web accessibility testing using
  axe-core engine and Playwright"; its licence field is empty.
- axe-core: "distributed under the Mozilla Public License, version 2.0"; "you can find on average 57%
  of WCAG issues automatically" ([axe-core README](https://github.com/dequelabs/axe-core/blob/develop/README.md)).
- `https://playwright.dev/python/docs/accessibility-testing` answers 404: Playwright for Python has no
  documented accessibility page.

**Decision.**
- `pytest-playwright==0.10.0` and `axe-playwright-python==0.1.10` join the `dev` dependency group, so
  `uv.lock` pins them with hashes and the OSV gate scans them. They are not in the image (`--no-dev`).
- Browser tests live in `tests/ui/` and carry the marker `ui`. `pyproject.toml` gets
  `addopts = "-ra -m 'not ui'"`, so `uv run pytest -q` and `make test` stay free of a browser.
  `make test-ui` runs `uv run pytest tests/ui -m ui -q`.
- A session fixture ingests the stub corpus into a temporary index and starts the app with uvicorn on
  a free port of `127.0.0.1`, wrapped in a small ASGI recorder that keeps each request body of
  `POST /v1/ask`. Tests read the recorder to check what the page sent (SC-007), so no Playwright
  request-inspection API is needed. Error cases (`401`, `422`, `503`, a network failure) and hostile
  answers (SC-003) are served with `page.route` and `route.fulfill`.
- CI gets a job `ui`: `uv sync --locked`, `uv run python -m playwright install --with-deps chromium`,
  `make test-ui`. It joins the `needs` of `ci-gate`. No job signs in to Entra ID.
- SC-010 runs axe through `axe-playwright-python` on the page in three states (empty, answered,
  error) and fails on a finding with impact `serious` or `critical`.
- Sign-in itself (US2) is not automated: it needs a person in Entra ID. It is the owner's check SC-006,
  recorded in `verification.md`.

**Alternatives.** Selenium (a separate driver to install and pin). A JavaScript test runner (a Node
toolchain and lockfile in a Python repository). A vendored `axe.min.js` under `tests/` in place of the
package: it is the fallback if the package cannot run against the page's content security policy
(A-107).

## R-08 Cost, size and deployment <!-- Source: spec.md#NFR-003, spec.md#NFR-007, spec.md#FR-005 -->

- No Azure resource is added (D-039), and the container app keeps `min_replicas = 0`, so the idle month
  costs what it cost after spec 001. The app registration change and the assignment setting have no
  listed price on the pages read (A-108).
- Static files add requests while someone has the page open; each is served by the same replica.
- The page's transfer size is measured by a test: the three files together stay under 60 kB
  uncompressed. The number is written in the chapter from the test's output.
- Deployment is the existing `deploy` workflow: the files are in the wheel, the auth config change is in
  `infra/app/main.tf`, and `scripts/smoke.sh` gains two checks. The app registration change is in
  `scripts/bootstrap.sh`, which the owner runs once after the merge that deploys the auth change, when
  its smoke check has passed (D-048). Until then the page loads but Entra ID refuses the sign-in.

## Decisions recorded in the plane

| Id | Decision | Section |
|---|---|---|
| D-043 | The page's files are in the package and served at `/` and `/ui/`; those exact paths are excluded from the built-in authentication and `Return401` stays | R-02, R-03 |
| D-044 | `GET /v1/session` (204 or 401) tells the page whether to send the browser to `/.auth/login/aad` | R-03 |
| D-045 | Superseded by D-049. Was: `Sec-Fetch-Site: cross-site` refused on `POST /v1/ask` | R-05 |
| D-046 | `scripts/bootstrap.sh` assigns the existing callers first and then switches assignment on | R-04 |
| D-047 | Browser tests with Playwright for Python behind the marker `ui`, in their own CI job; accessibility with axe | R-07 |
| D-048 | The auth change merges and deploys first; the owner runs the bootstrap step after it | R-08 |
| D-049 | Cross-site requests: JSON content type required; `POST /v1/ask` accepts only `Sec-Fetch-Site: same-origin`, `none` or no header; no CORS | R-05 |
| D-050 | The trace view shows tool arguments and the redacted tool result | R-01 |

## Assumptions

Carried from the spec: A-001 (confirmed in R-01), A-002 (confirmed in R-02), A-003 (R-07), A-004 (the
checks V1 to V4 of R-03), A-005 (restated in R-01), A-006, A-007, A-008 (R-04), A-009 (R-03).

New, numbered from A-101 so that they cannot be confused with the spec's:
- **A-101** `/.auth/login/aad` can be opened while the action is `Return401`, and an excluded path is
  served to a request without a session. Checked by V1. Fallback F1.
- **A-102** A session from an ID-token sign-in passes `allowedApplications` and gives the app an object
  id claim. Checked by V2 and V3. Fallback F2.
- **A-103** The default app role is enough for the deploy identity's app-only token when assignment is
  required. Checked by the smoke check after the bootstrap step. Fallback in R-04.
- **A-104** The owner may assign app roles on this service principal in the lab tenant.
- **A-105** Admin consent for sign-in can be given, or is not needed, in the lab tenant. Fallback F4 for
  A-104 and A-105.
- **A-106** hatchling puts the non-Python files of `src/hrbot/ui/static/` into the wheel. Checked by
  the image job, which asks the built image for `/`.
- **A-107** `playwright install --with-deps chromium` installs only Chromium, and axe can run on a page
  with this content security policy. Checked by the Setup and accessibility tasks.
- **A-108** The Entra ID changes have no cost.
- **A-109** axe reports an `impact` of `minor`, `moderate`, `serious` or `critical` for each finding.
  Checked by the accessibility task from a real result.
- **A-110** After `/.auth/logout` the platform returns the browser to a page from which the user can
  reach `/` again. Checked with the owner in the US2 phase; the outcome is recorded, and no fallback is
  needed, because the page works whichever address the platform picks.
