# llm-landing-lab

A hands-on path from demo to production LLM app: an HR assistant built on the perceive-reason-remember-act architecture, growing from basic RAG to Agentic RAG with multi-hop retrieval, deployed on Azure.

**Status:** stage 1 (basic RAG on the offline stub provider) runs locally. Later stages are specified in [`specs/001-llm-landing-lab/`](specs/001-llm-landing-lab/) and are not built yet.

## Run stage 1 locally

```
uv sync --locked      # install the locked dependencies
make run              # ingest the corpus, then serve the API on 127.0.0.1:8000
make smoke-local      # in one command: ingest, start the app, ask one question, stop the app
```

Follow the chapters: [architecture](docs/00-architecture.md) and [basic RAG](docs/01-basic-rag.md).

## Local setup

```
make setup      # enable the gitleaks pre-commit hook
make gitleaks   # full-history secret scan (docker)
```
