# Data model: LLM Landing Lab

> seq: 001 · from spec.md § Key Entities · 2026-11-09, revised 2026-12-04 (M4, M5, L1), 2026-12-06 (L20, L31) and 2026-12-07 (M16, M17)

<!-- Source: spec.md#Key-Entities, spec.md#FR-001, spec.md#FR-002 -->
## Index (SQLite, `data/index/hr-<provider>.sqlite`)

One file per embedding provider (`hr-stub.sqlite`, `hr-azure.sqlite`), so vectors from one provider are never
read by the other.

```sql
CREATE TABLE meta      (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- keys: schema_version, embedding_provider, embedding_model, embedding_dim, corpus_hash, built_at

CREATE TABLE documents (
  id           TEXT PRIMARY KEY,          -- path relative to corpus root, e.g. "leave/parental.md"; never starts with "_" in a default index (plan.md § Ingest)
  source_path  TEXT NOT NULL,
  content_hash TEXT NOT NULL,             -- sha256 of file bytes
  title        TEXT NOT NULL,
  type         TEXT NOT NULL CHECK (type IN ('md','pdf')),
  ingested_at  TEXT NOT NULL              -- ISO-8601 UTC
);

CREATE TABLE chunks (
  id           TEXT PRIMARY KEY,          -- sha256(document_id || '\n' || ordinal || '\n' || text)  → idempotency (FR-002)
  document_id  TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  ordinal      INTEGER NOT NULL,
  text         TEXT NOT NULL,
  embedding    BLOB NOT NULL,             -- float32 little-endian, length = embedding_dim
  UNIQUE (document_id, ordinal)
);
```

`content_hash` on a chunk (spec) is the chunk `id`. `corpus_hash` = sha256 of the sorted chunk ids.

<!-- Source: spec.md#FR-005 -->
## Conversation (in memory)

`{principal_id: str, id: str, turns: deque[Turn](maxlen=MEMORY_MAX_TURNS), created_at, last_seen}`;
`Turn = {role, text_redacted}`. The store key is `(principal_id, id)` (D-014): `principal_id` is the Entra object
id in Azure and `DEMO_PRINCIPAL_ID` locally. Evicted after 30 min idle or when 1,000 conversations are held (LRU).

<!-- Source: spec.md#FR-008 -->
## Trace

```json
{
  "request_id": "uuid", "mode": "rag|agentic", "latency_ms": 0,
  "steps": [
    {"kind": "retrieve|tool|llm|guardrail", "sub_query": "…", "chunk_ids": ["…"],
     "tool": {"name": "get_leave_balance", "args": {}, "result_redacted": "…"},
     "tokens": {"prompt": 0, "completion": 0}, "model": "gpt-5.4-mini"}
  ],
  "refusal": null
}
```

`refusal` (when set): `{"code": "injection|off_topic|content_filter|content_filter_error", "stage": "input|passage|output"}`.

<!-- Source: spec.md#FR-009, spec.md#NFR-008 -->
## EvalCase (`eval/sets/v1.jsonl`, one per line)

`{"id": "EC-001", "question": "…", "expected_answer": "…", "expected_sources": ["leave/parental.md"], "hops": 1, "split": "test"}`

`split` is `dev` for 10 cases (5 single-hop, 5 multi-hop) used only to tune `RELEVANCE_THRESHOLD`, and `test`
for the rest. Reports cover `test` cases only.

<!-- Source: spec.md#FR-010 -->
## DomainCase (`eval/sets/domain-v1.jsonl`, one per line)

`{"id": "DC-001", "question": "…", "label": "off_topic", "split": "dev"}`

24 cases: 12 `off_topic` and 12 `on_topic`, 6 of each with `split: dev` and 6 with `split: test`. An `on_topic`
question contains no term of `src/hrbot/guardrails/hr_keywords_v1.txt`, so only the similarity signal can let
it pass. `dev` tunes `DOMAIN_THRESHOLD`; the report covers `test` only (plan.md § Guardrails, D-020).

## DomainReport (`<out>/latest-domain.json`)

```json
{
  "provider": "azure", "git_sha": "…", "domain_set": "v1", "keywords": "v1",
  "thresholds": {"domain": 0.0, "relevance": 0.0},
  "counts": {"on_topic": 6, "off_topic": 6},
  "on_topic":  {"refused": 0, "idk": 0, "answered": 6},
  "off_topic": {"refused": 5, "idk": 1, "answered": 0},
  "cases": [{"id": "DC-001", "label": "off_topic", "keyword": false, "similarity": 0.0, "outcome": "refused"}]
}
```

`outcome` is `refused` (the gate or another guardrail refused), `idk` (the fixed "I don't know" answer) or
`answered`. The numbers above are illustrative. `<out>` follows the EvalReport rule below; the Azure
`eval/reports/latest-domain.json` is committed.

## EvalReport (`<out>/<run_id>.json`, copied to `<out>/latest-<mode>.json`)

`params.temperature` is `0`, or `"default"` when the model rejects the parameter (A-031). `counts` is the number
of `test` cases behind each subset's metrics (the numbers in the example below are illustrative). `latency_ms` is measured in
process, from the question to the final answer (plan.md § Evaluation).

`<out>` is `eval/reports/` for Azure runs and `eval/reports/stub/` for stub runs. Only
`eval/reports/latest-rag.*`, `eval/reports/latest-agentic.*` and `eval/reports/latest-domain.json` are
committed. Each case carries `refused` and `refusal_code` (`null` when not refused).

```json
{
  "run_id": "2026-11-20T10-00-00Z-rag", "mode": "rag", "git_sha": "…",
  "models": {"chat": "gpt-5.4-mini@2026-03-17", "embed": "text-embedding-3-small@1", "judge": "gpt-5.4-mini@2026-03-17"},
  "prompt_versions": {"answer": "v1", "judge": "v1", "planner": "v1"},
  "provider": "azure", "corpus_hash": "…", "eval_set": "v1",
  "params": {"temperature": 0},
  "counts": {"all": 40, "single": 25, "multi": 15},
  "metrics": {"all": {"retrieval_hit_rate": 0.0, "groundedness": 0.0, "correctness": 0.0, "p95_latency_ms": 0},
              "single": {}, "multi": {}},
  "cases": [{"id": "EC-001", "retrieval_hit": true, "groundedness": 1.0, "correctness": 1.0, "latency_ms": 0, "refused": false, "refusal_code": null}]
}
```

<!-- Source: spec.md#FR-007, spec.md#FR-012 -->
## MockEmployee (`data/mock_hr/employees.json`, synthetic)

`{"id": "E-1001", "start_date": "2023-04-01", "leave_balances": {"vacation": 12.5, "sick": 5, "parental": 0}, "carryover_cap_days": 5}`
