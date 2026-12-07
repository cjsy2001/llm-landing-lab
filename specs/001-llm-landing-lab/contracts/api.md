# API contract: hrbot

> seq: 001 · 2026-11-09, revised 2026-12-04, 2026-12-06 and 2026-12-07 · FastAPI also serves the generated OpenAPI at `/openapi.json` (local only; disabled when `ENV=azure`)

<!-- Source: spec.md#FR-003, spec.md#FR-008, spec.md#FR-011 -->
## `POST /v1/ask`

Auth: in Azure, a bearer access token for audience `api://<app client id>` (enforced by Container Apps built-in
auth, which returns **401** without one; get one with `az account get-access-token --resource api://<app client
id>`). The app then reads the caller from `X-MS-CLIENT-PRINCIPAL`; with `ENV=azure`, a request whose header is
missing or cannot be parsed gets **401** `{"detail":"unauthenticated"}` from the app itself, and the demo
principal is never used. Locally (`ENV` other than `azure`), no auth, the header is ignored and the caller is
the fixed demo principal.

Request:
```json
{"question": "How many days of parental leave do I get?", "conversation_id": "optional-string", "mode": "rag", "debug": false}
```
- `question`: 1–2,000 chars. `mode`: `rag` (default) | `agentic`. Unknown fields → 422.
- `mode: agentic` is available from tag `stage-3`. Before that (`stage-1`, `stage-2`) it returns 422 with the
  detail `agentic mode is not available in this stage`.
- `conversation_id`: scoped to the caller (D-014). An id that belongs to another caller starts a new, empty
  conversation; it never returns or uses the other caller's turns.

Response 200:
```json
{
  "answer": "…",
  "citations": [{"document_id": "leave/parental.md", "chunk_id": "…", "snippet": "…"}],
  "conversation_id": "…",
  "refused": false,
  "refusal_code": null,
  "trace": null
}
```
- "I don't know" answers have `citations: []`, `refused: false`.
- Guardrail refusals have `refused: true` and `refusal_code` in `injection | off_topic | content_filter | content_filter_error`.
- `trace` is the Trace object (data-model.md) when `debug: true`.

Errors: 401 (Azure only: from the platform without a valid token, from the app without a valid principal
header), 422 (validation, or `agentic` before stage 3), 503 (provider unavailable, after one retry).

The answer, planner and judge calls use the `TEMPERATURE` setting (default `0`), the same value the eval uses.

## `GET /healthz`

Unauthenticated (excluded in the auth config). 200 `{"status":"ok","index_chunks":1234,"provider":"azure|stub","env":"azure|local"}`;
`env` and `provider` let the deploy smoke check prove that the app runs with `ENV=azure` and `PROVIDER=azure`;
503 with the failing check named if the index is not loaded or the provider token cannot be obtained.
