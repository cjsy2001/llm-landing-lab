# llm-landing-lab

A hands-on path from demo to production LLM app: an HR assistant built on the perceive-reason-remember-act architecture, growing from basic RAG to Agentic RAG with multi-hop retrieval, deployed on Azure.

**Status:** stage 1 (basic RAG on the offline stub provider) runs locally. Later stages are specified in [`specs/001-llm-landing-lab/`](specs/001-llm-landing-lab/) and are not built yet.

## Run stage 1 locally

```
uv sync --locked      # install the locked dependencies
make run              # ingest the corpus, then serve the API on 127.0.0.1:8000
make smoke-local      # in one command: ingest, start the app, ask one question, stop the app
```

Follow the chapters: [architecture](docs/00-architecture.md), [basic RAG](docs/01-basic-rag.md) and
[hardening](docs/02-hardening.md): auth, guardrails, eval numbers, CI, the Azure deployment and how to call
the deployed app.

## Azure: cost and teardown

Stage 2 deploys the app to Azure (resource group `rg-stf-llm-landing-lab`, region `eastus2`). The owner
runs `scripts/bootstrap.sh --alert-email <address>` once before the first deploy; it also sets a $10 a
month budget alert on the resource group.

Every resource carries the tags `project`, `spec`, `owner`, `product_line` and `environment`. The last two
are required by tag policies on the subscription in use; `--product-line` and `--environment` in the
bootstrap script and the Terraform variables of the same names change their values.

**Idle cost.** With no traffic the app is scaled to zero and a month costs about **$0.01** (the Terraform
state blob; at most about $5.08 if the Azure Container Registry fallback is in use). Requests cost tokens
on top. The table is in [`plan.md` § Cost](specs/001-llm-landing-lab/plan.md).

**Teardown.**

```
make teardown ARGS=--dry-run   # print the commands; makes no Azure call and needs no login
make teardown                  # delete everything, after `az login` (asks for confirmation)
```

Use `make teardown`, not a bare `az group delete`. A deleted Azure OpenAI account keeps its name for 48
hours unless it is purged, and a deleted Log Analytics workspace keeps its name for 14 days unless it is
deleted permanently, so after a bare group delete the next deploy fails on both names.
`scripts/teardown.sh` deletes the workspace permanently, deletes and purges the OpenAI account, deletes
the resource group (the Terraform state goes with it), deletes the `llmlab-api` app registration, and then
checks that nothing is left. To deploy again, run the bootstrap script again and set the new secret values.

The script prints nothing while Azure works. In the rehearsal of 2026-12-21 the purge of the OpenAI account
took about 30 minutes. Creating it took 27 minutes in the first deploy and about one minute in the deploy
after the rehearsal. Let it run.

## Local setup

```
make setup      # enable the gitleaks pre-commit hook
make gitleaks   # full-history secret scan (docker)
```
