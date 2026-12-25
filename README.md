# llm-landing-lab

A hands-on path from demo to production LLM app: an HR assistant built on the perceive-reason-remember-act architecture, growing from basic RAG to Agentic RAG with multi-hop retrieval, deployed on Azure.

**Status:** all three stages are built. Stages 1 and 3 run on your machine with an offline stub provider.
Stage 2 adds the Azure deployment. The spec, plan and tasks are in
[`specs/001-llm-landing-lab/`](specs/001-llm-landing-lab/). A second spec,
[`specs/002-eval-rigor/`](specs/002-eval-rigor/), checks the difference between the two modes with repeated
runs.

## Quickstart

You need `uv`, `make`, `curl` and `jq`. Nothing here needs a network model or an Azure account.

```
uv sync --locked      # install the locked dependencies
make run              # ingest the corpus, then serve the API on 127.0.0.1:8000
make smoke-local      # in one command: ingest, start the app, ask one question, stop the app
```

With `make run` up, ask a question in each mode:

```
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"How many days of parental leave do I get?"}'
curl -s -X POST http://127.0.0.1:8000/v1/ask -H 'Content-Type: application/json' -d '{"question":"What is my vacation leave balance?","mode":"agentic","debug":true}'
```

The stub is not a model: it extracts sentences and follows a fixed plan. The answers of real models are in
the chapters.

## Stages and chapters

Each stage is a git tag. `git checkout <tag>` gives the code of that stage, and its chapter says what was
measured at that tag. The eval work of spec 002 has no tag.

| Stage | Tag | What it adds | Chapter |
|---|---|---|---|
| 1 | `stage-1` | Basic RAG: ingest, retrieve, a cited answer, conversation memory, a request trace | [01-basic-rag.md](docs/01-basic-rag.md) |
| 2 | `stage-2` | Hardening: Azure OpenAI, login, guardrails, an eval harness, CI gates, the Azure deployment | [02-hardening.md](docs/02-hardening.md) |
| 3 | `stage-3` | Agentic RAG: a tool-calling loop with multi-hop retrieval and a leave-balance tool | [03-agentic.md](docs/03-agentic.md) |
| Eval rigor | none | Harder questions, a series of runs per mode, a comparison with a verdict per kind of question | [05-eval-rigor.md](docs/05-eval-rigor.md) |

Start with [00-architecture.md](docs/00-architecture.md). Whether agentic answers more correctly than rag
is in [04-results.md](docs/04-results.md). That chapter is generated from two series of runs, one per mode,
and their comparison. Latency and groundedness are in the series summaries
([rag](eval/reports/series/rag/series.md), [agentic](eval/reports/series/agentic/series.md)). How the series
and the comparison work is in [05-eval-rigor.md](docs/05-eval-rigor.md).

## Checks

```
make test        # the pytest suites
make lint        # ruff and mypy
make doccheck    # run documented commands, check relative links and the generated results chapter
make scan        # gitleaks, OSV-Scanner, hadolint and Trivy (needs docker)
```

The eval has its own checks. They need no Azure:

```
make eval-series MODE=rag RUNS=2 SERIES=try FRESH=1     # run one mode twice with the stub and summarise
uv run python scripts/eval_compare.py eval/reports/series/rag/series.json eval/reports/series/agentic/series.json   # verdicts from the committed series
```

## Deploy to Azure

The owner does these once, in this order. The details are in [02-hardening.md](docs/02-hardening.md).

1. **Bootstrap.** After `az login` in the subscription that will hold the lab:

   ```
   scripts/bootstrap.sh --alert-email <address>
   ```

   It creates the resource group, the Terraform state storage, the deploy identity with a GitHub OIDC
   credential, a budget alert and the `llmlab-api` app registration. `--dry-run` prints the commands and
   runs none.
2. **Secrets.** Set the values the script prints as GitHub Actions secrets: `AZURE_CLIENT_ID`,
   `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` and `API_APP_CLIENT_ID`. `EVAL_PRINCIPAL_OBJECT_ID` is
   optional and lets you run the Azure eval yourself. None of them is a password: the workflow logs in
   with OIDC and the app uses a managed identity.
3. **Protection.** `scripts/protect.sh` sets the ruleset on `main` (a pull request with the checks `ci-gate`
   and `gitleaks`) and limits the `azure-prod` environment to `main`.
4. **Deploy.**

   ```
   make deploy
   ```

   It starts the deploy workflow on `main`. The workflow also runs on every push to `main`.

Two things to know about a first deploy:

- **Run `make deploy` a second time after a deploy into an empty resource group.** Application Insights
  creates an alert rule of its own some minutes after it is first created. The workflow tags that rule,
  but the rule can appear after the first deploy has ended. Until the next deploy tags it, not every
  resource carries the five tags.
- **If the app job cannot pull the image, make the package public.** The app pulls the image from the
  GitHub container registry without a credential. In this lab's deploys the package was public without any
  action. If it is not, open the package's own settings page (not the repository settings), Danger Zone,
  Change visibility, then re-run the app job. The bootstrap script prints the link.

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
