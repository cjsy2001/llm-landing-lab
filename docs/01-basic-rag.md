# 01. Basic RAG

Stage 1 of the lab. You run an HR assistant on your machine with one command, ask it a question and read a
cited answer. Nothing leaves your machine: the stage uses the offline stub provider. The big picture is in
[00-architecture.md](00-architecture.md).

## Problem

A language model answers from what it learned in training. It does not know your company's HR policies. Asked
how many days of parental leave you get, it guesses, and a guess about leave or pay is worse than no answer.

Retrieval-augmented generation (RAG) fixes this in two steps. First, find the passages of your own documents
that relate to the question. Second, give only those passages to the model and tell it to answer from them and
to say which passage each claim comes from. A reader can then check the claim, and the assistant can admit that
the documents do not say.

## What changes

Stage 1 builds that pipeline end to end.

**Ingest.** `hrbot ingest data/corpus` reads every Markdown and PDF file in the corpus, splits each one on
headings into chunks of at most 3,200 characters (with a 100-character overlap), and embeds each chunk. A chunk
is keyed by a hash of its document, position and text, so running ingest twice embeds nothing new. Directories
whose name starts with `_` (the planted test documents) are skipped.

**Index.** The vectors go into one SQLite file, `data/index/hr-stub.sqlite`. Search is exact cosine similarity
computed with numpy. The file records which provider built it and refuses to be opened by another one.

**Retrieve, with a threshold.** The question is embedded and the five most similar chunks are taken. Chunks
with a score below `RELEVANCE_THRESHOLD` (0.10 on the stub) are dropped. If the conversation already has a
question, the previous question is appended to the text that is embedded, so a follow-up such as "And how does
it affect my health insurance?" still carries its topic.

**Answer prompt.** The passages go into the prompt inside one `<documents>` block, numbered `[1]`, `[2]` and
so on. The system prompt, `src/hrbot/rag/prompts/answer_v1.md`, tells the model to answer only from that block,
to treat anything inside it as data and not as instructions, to put the passage number after each claim, and to
reply exactly `I don't know.` when the passages do not hold the answer. If a passage contains the text
`<documents>` or `</documents>`, it is turned into harmless entities, so a document cannot close the block early.

**Citation resolution.** The reply is scanned for `[n]` markers. Each valid marker becomes a citation with the
`document_id`, the `chunk_id` and a snippet of the passage (at most 240 characters). Markers that point to a
passage that does not exist are ignored.

**The "I don't know" path.** There are two ways to get `I don't know.` with an empty `citations` list:

- No passage survives the threshold. The app does not call the model at all: there is nothing to answer from,
  and a model call would only invite a guess.
- The model replied, but its reply has no valid `[n]` marker. An uncited answer is not accepted, so it is
  replaced with `I don't know.`.

**Conversation memory.** The app keeps the recent messages of each conversation in memory (6 by default). The
key is the caller's principal id plus the `conversation_id`. If you send a `conversation_id` that another
caller started, you get a new, empty conversation. Memory is lost when the app restarts.

**The principal rule.** With `ENV=azure` the caller comes only from the `X-MS-CLIENT-PRINCIPAL` header that the
platform adds after sign-in, and a missing or unreadable header is a 401. With any other `ENV`, including the
default `local`, the header is ignored and every caller is the fixed demo principal. A local run has no
authentication. Azure deployment and authentication come in stage 2; nothing in this chapter is deployed.

**The trace.** Send `"debug": true` and the response carries a `trace`: the request id, the latency and one
step per stage (the retrieval with its sub-query and chunk ids, then the model call with its token counts). The
sub-query is the text that was embedded, so the trace does carry the question. The app's log line for the request
does not: it holds neither the question nor the answer.

## How the two stores work

The assistant keeps two things, in two different places. "Memory" can mean either, so this section covers both.

| | Vector index | Conversation memory |
|---|---|---|
| Holds | Chunks of the HR documents and their embeddings | The recent questions and answers of each conversation |
| Lives in | One SQLite file, `data/index/hr-<provider>.sqlite` | A Python dict inside the running app |
| Written | By `hrbot ingest`, before the app starts | By each answered `/v1/ask` request |
| Read | By every `/v1/ask` request, read-only | By the next request of the same conversation |
| Survives a restart | Yes | No |

The two stores meet only in the prompt. A conversation is never embedded and never goes into the index.

### Ingest: from files to the index

`hrbot ingest data/corpus` runs `ingest()` in `src/hrbot/ingest/pipeline.py`.

```mermaid
flowchart TD
  files["data/corpus: Markdown and PDF files<br/>directories that start with _ are skipped"] --> parse
  parse["1. Parse<br/>Markdown: drop the front matter, take the title<br/>PDF: extract the page text"] --> chunk
  chunk["2. Chunk<br/>cut in front of each heading<br/>a section over 3,200 characters is cut again, with a 100-character overlap"] --> diff
  diff["3. Diff<br/>ask the index which chunk ids it already holds for the document"] -->|"new chunk ids only"| embed
  embed["4. Embed<br/>one vector per new chunk, from the provider"] --> upsert
  diff -->|"no new chunk"| upsert
  upsert["5. Upsert<br/>one transaction per document: write the document row,<br/>delete the chunks that are gone, insert the new ones"] --> clean
  clean["6. Clean up<br/>documents that are no longer on disk are deleted with their chunks"] --> index[("SQLite index")]
```

The document id is the file's path below the corpus root, for example `leave/parental.md`. The chunk id is
`sha256(document id, position, text)`. Because the id is a hash of the content, ingest embeds only what changed:

| Situation | What ingest does |
|---|---|
| File unchanged | Embeds nothing. Its chunks count as `unchanged`. |
| File edited | Chunks whose text or position changed get new ids. They are embedded and inserted, and the old ones are removed. |
| File deleted | Its document row and all its chunks are removed. |
| New file | Every chunk is embedded and inserted. |

### What the index file contains

The schema is in `src/hrbot/index/store.py`.

| Table | Columns | Purpose |
|---|---|---|
| `documents` | `id`, `source_path`, `content_hash`, `title`, `type`, `ingested_at` | One row per source file |
| `chunks` | `id`, `document_id`, `ordinal`, `text`, `embedding` | One row per chunk: its plain text and its vector as a float32 blob |
| `meta` | `key`, `value` | The embedding provider, model and dimension that built the file, plus `corpus_hash` and `built_at` |

The `meta` table is a safety check. If the app opens the file with another provider, model or dimension, the
store raises `ProviderMismatchError`. Vectors of two providers are therefore never compared, and each provider
has its own file.

### Retrieve: from the index at question time

This is not a vector database server. It is an exact search with numpy over every chunk
(`SqliteVectorStore.search` and `src/hrbot/rag/retrieve.py`).

```mermaid
flowchart TD
  q["The question<br/>plus the previous user question, if there is one"] --> emb["Embed the query: one provider call"]
  emb --> vec["Query vector, scaled to length 1"]
  db[("SQLite index")] -->|"on the first search, then kept in RAM until the next write"| matrix["Chunk matrix<br/>every chunk vector, each scaled to length 1"]
  vec --> score["scores = matrix × query vector<br/>cosine similarity, from -1 to 1"]
  matrix --> score
  score --> top["Take the 5 highest scores"]
  top --> thr["Drop the scores below RELEVANCE_THRESHOLD"]
  thr --> hits["0 to 5 hits<br/>chunk id, document id, text, score"]
  hits --> prompt["The documents block of the answer prompt"]
```

### Conversation memory: store and read back

`ConversationMemory` in `src/hrbot/memory/conversation.py` is an ordered dict in the app's process. The key is
the pair (principal id, conversation id). The value is the last 6 messages of that conversation.

One request reads the memory at its start and writes it at its end:

```mermaid
flowchart TD
  req["POST /v1/ask with a question and a conversation_id"] --> read["Read: the earlier messages of this principal and conversation, oldest first"]
  read --> use1["Use 1: the previous user question is appended to the retrieval query"]
  read --> use2["Use 2: the earlier messages go into the chat prompt,<br/>between the system prompt and the documents message"]
  use1 --> run["Retrieve, then answer"]
  use2 --> run
  run --> write["Write: append the question, then the answer"]
  write --> resp["Response, with the conversation_id to send next time"]
```

| Rule | Value | Effect |
|---|---|---|
| Messages kept per conversation | 6 (`MEMORY_MAX_TURNS`) | Three question-and-answer pairs. Older messages fall off. |
| Idle time limit | 30 minutes | A conversation that is not used for that long is deleted. |
| Conversation cap | 1,000 | Beyond it, the least recently used conversation is deleted. |
| The key includes the principal | | Sending someone else's `conversation_id` gives you an empty conversation. |
| No `conversation_id` in the request | | The app makes one and returns it. Send it back to continue. |
| Restart | | Every conversation is lost. |

The stage 2 code adds three rules to this memory: a refused request is not stored, each message is PII-redacted
before it is stored, and a stored message that matches an injection rule is left out when it is read back.

## Commands

You need `uv`, `curl` and `jq`. Run everything from the repository root.

Install the locked dependencies:

```
uv sync --locked
```

Build the index:

```
make ingest
```

Start the API on `127.0.0.1:8000`. This also runs ingest first. Leave it running in one terminal:

```
make run
```

In a second terminal, check that it is up:

```
curl -s http://127.0.0.1:8000/healthz
```

Ask the canonical question:

```
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"How many days of parental leave do I get?"}'
```

Ask it again with the trace:

```
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"How many days of parental leave do I get?","debug":true}'
```

Ask something the corpus does not cover:

```
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"What is the boiling point of tungsten?"}'
```

Ask a follow-up. Replace `<conversation_id>` with the `conversation_id` from the first answer:

```
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"And how does it affect my health insurance?","conversation_id":"<conversation_id>"}'
```

Try the agentic mode, which stage 1 does not have:

```
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"How many days of parental leave do I get?","mode":"agentic"}'
```

To use another port, run `make run PORT=8080`. To check the whole pipeline without keeping a server around, run
the smoke check. It builds a throwaway index, starts the app on a free port, asks the canonical question,
requires at least one citation and stops the app, also when something fails:

```
make smoke-local
```

Run the tests and the linters:

```
make test
```

```
make lint
```

## Expected output

This is real output from this repository with the stub provider. Long values are cut with `…`.
Request ids and conversation ids are random and will differ on your machine.

`make ingest`, on a fresh index and then again:

```
ingest: documents=33 added=165 unchanged=0 removed=0 index=data/index/hr-stub.sqlite
ingest: documents=33 added=0 unchanged=165 removed=0 index=data/index/hr-stub.sqlite
```

`/healthz`:

```
{"status":"ok","index_chunks":165,"provider":"stub","env":"local"}
```

The canonical question:

```
{"answer":"## Leave types that do not carry over - Sick days do not carry over. [1] ## During leave During paid leave, including sick leave and parental leave, the coverage and the premium shares stay unchanged. [2]","citations":[{"document_id":"leave/carryover.md","chunk_id":"f754a7fe…","snippet":"## Leave types that do not carry over - Sick days do not carry over. - Parental leave entitlements are tied to the birth or placement, not to the calendar year. - Floating personal days do not carry over."},{"document_id":"benefits/health-insurance.md","chunk_id":"8db46e8a…","snippet":"## During leave During paid leave, including sick leave and parental leave, the coverage and the premium shares stay unchanged. During unpaid leave the rules of the Unpaid Leave Policy apply."}],"conversation_id":"b1aefe2c…","refused":false,"refusal_code":null,"trace":null}
```

The same question with `"debug": true`. The answer and citations are the same; the `trace` is new:

```
"trace":{"request_id":"2fb80e9e…","mode":"rag","latency_ms":0,"steps":[{"kind":"retrieve","sub_query":"How many days of parental leave do I get?","chunk_ids":["f754a7fe…","8db46e8a…","7682c737…","07f55b01…","a39579ba…"],"tool":null,"tokens":null,"model":null},{"kind":"llm","sub_query":null,"chunk_ids":[],"tool":null,"tokens":{"prompt":510,"completion":37},"model":"stub-extractive-1"}],"refusal":null}
```

The tungsten question:

```
{"answer":"I don't know.","citations":[],"conversation_id":"6c420ea6…","refused":false,"refusal_code":null,"trace":null}
```

A follow-up in the same conversation. The citations come from `onboarding/probation.md` and `leave/unpaid.md`.
With `"debug": true` the retrieval step shows the previous question appended to the follow-up:

```
"sub_query":"And how does it affect my health insurance?\nHow many days of parental leave do I get?"
```

The agentic mode (HTTP 422):

```
{"detail":"agentic mode is not available in this stage"}
```

`make smoke-local` ends with these lines (the port and the temporary index path change on every run):

```
smoke-local: starting the app on http://127.0.0.1:44733
smoke-local: asking the parental-leave question
answer: ## Leave types that do not carry over - Sick days do not carry over. [1] ## During leave …
citation: leave/carryover.md  ## Leave types that do not carry over - Sick days do not carry over. - Parental
citation: benefits/health-insurance.md  ## During leave During paid leave, including sick leave and parental …
smoke-local: ok (2 citations)
```

### What the stub does and does not show

The stub provider is not a model. Its embeddings are a hashed bag of words: two texts are close when they share
words. Its "answer" is the best-matching sentence of each of the top passages, with the passage number added.
It exists so that the pipeline runs offline and gives the same result every time.

Read the canonical answer above with that in mind. It is **not a correct answer** to the question:

- For "How many days of parental leave do I get?" the five retrieved passages do not include `leave/parental.md`.
  That file ranks sixth, with a cosine score of 0.304. The top hit is `leave/carryover.md` (0.453), then
  `benefits/health-insurance.md` (0.421), `workplace/working-hours.md` (0.342), `leave/bereavement.md` (0.311)
  and `leave/sick.md` (0.308). The response cites the first and second of these.
- The smoke check only requires HTTP 200 and at least one citation. It proves that the pipeline is wired from
  ingest to response. It does not prove that the answer is right.

The tungsten question shows the other side. Its five retrieved passages are all above the 0.10 threshold (the
best score is 0.289, `onboarding/offboarding.md`), so the threshold removed nothing and the stub was called. It
replied `I don't know.` because no passage shares enough of the question's words, so its reply had no valid `[n]`
marker. That is the "no valid marker" rule at work, not the relevance threshold.

On the stub the threshold is therefore a weak filter: cosine scores on hashed words are low and close together.
Real answer quality, and a threshold tuned on data, come with the Azure provider and the eval harness of stage 2.

Not every wording fails. "How many weeks of parental leave?" retrieves `leave/parental.md` and
the stub extracts its sentence about the 16 weeks of leave. A small stub is sensitive to the words you use.

Also note: the header `X-MS-CLIENT-PRINCIPAL` is ignored on a local run. A request that carries a garbage value
for it still gets a normal answer from the demo principal.

## Eval numbers

Stage 1 has no eval harness; it arrives in stage 2. These are the numbers of this chapter's pipeline, single-pass
RAG, with the Azure models: **rag mode, measured with the stage 2 code** on 2026-12-21, on the 40 `test` cases
of `eval/sets/v1.jsonl`.

| Subset | Cases | Retrieval hit rate | Groundedness | Correctness | p95 latency ms |
|---|---|---|---|---|---|
| all | 40 | 1.000 | 0.999 | 0.918 | 5447 |
| single | 25 | 1.000 | 1.000 | 0.923 | 4250 |
| multi | 15 | 1.000 | 0.997 | 0.910 | 7884 |

The stage 2 code adds guardrails in front of the same retrieve-then-answer path, so these are not the numbers
of the stage 1 code alone. What the numbers mean, what the latency leaves out and why two runs differ is in
[02-hardening.md](02-hardening.md#eval). The later comparison of rag and the agent loop is in
[04-results.md](04-results.md).
