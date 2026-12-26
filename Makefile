.PHONY: print-yq-image help doctor setup gitleaks run ingest eval eval-series domain-check test test-ui ui-check lint shellcheck scan smoke-local tf-init tf-plan deploy teardown doccheck

# D-024: the tfenv shim default is 0.13.7 on the dev machine; pin 1.17.1 for every recipe.
# ':=' (not '?=') so an inherited TFENV_TERRAFORM_VERSION=0.13.7 from the shell cannot win;
# a command-line override (make TFENV_TERRAFORM_VERSION=...) still can. Harmless where tfenv is absent.
export TFENV_TERRAFORM_VERSION := 1.17.1

SHELLCHECK_IMAGE := koalaman/shellcheck:v0.12.0@sha256:58f379f5dc85dd049c9795f66706745f7cf9c8638f5149f4a5b87c0d42de4149
YQ_IMAGE := mikefarah/yq:4.54.3@sha256:7834187596ad56fd5a81436114e0b0b9dd54c91bb43946d1f7145b2be5f9c3d2
YQ = docker run --rm -i -v "$(CURDIR):/workdir" -w /workdir $(YQ_IMAGE)

# scripts/check_workflows.sh reads the pinned yq image from here instead of repeating the reference.
print-yq-image:
	@echo '$(YQ_IMAGE)'

help: ## list the targets
	@grep -hE '^[a-z][a-z-]*:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

doctor: ## check that the required tools are on the path (terraform >= 1.6)
	@missing=0; \
	for t in uv docker jq gh az terraform; do \
	  command -v $$t >/dev/null 2>&1 || { echo "doctor: missing tool: $$t"; missing=1; }; \
	done; \
	[ $$missing -eq 0 ] || exit 1; \
	v=$$(terraform version 2>/dev/null | head -n1 | sed -E 's/^[^0-9]*([0-9]+\.[0-9]+\.[0-9]+).*/\1/'); \
	case "$$v" in [0-9]*) ;; *) echo "doctor: cannot parse 'terraform version' (terraform)"; exit 1;; esac; \
	if [ "$$(printf '%s\n1.6.0\n' "$$v" | sort -V | head -n1)" != "1.6.0" ]; then \
	  echo "doctor: terraform $$v is below 1.6 (terraform)"; exit 1; \
	fi; \
	echo "doctor: ok (terraform $$v)"

setup: ## install the secret-scanning git hook
	git config core.hooksPath .githooks

gitleaks: ## full-history secret scan (docker)
	docker run --rm -v "$(CURDIR):/repo" -w /repo zricethezav/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f git --redact --no-banner --config .gitleaks.toml

PORT ?= 8000

run: ## ingest, then serve the API on 127.0.0.1 (PORT=8000; stub provider unless PROVIDER is set)
	uv run hrbot ingest data/corpus
	uv run uvicorn hrbot.api.app:create_app --factory --host 127.0.0.1 --port $(PORT)

ingest: ## build the local index from data/corpus (PROVIDER=stub unless set)
	uv run hrbot ingest data/corpus

MODE ?= rag
EVAL_SET ?= eval/sets/v1.jsonl

# MODE=rag|agentic, LIMIT=N, SUBSET=single|multi|chained|wide|personal|headline, OUT=dir are
# optional. PROVIDER (and INDEX_PATH) reach both commands through the environment. The stub index
# is (re)built first: it is local, deterministic and unchanged files are skipped. Azure ingest
# costs embedding calls, so run `make ingest PROVIDER=azure` yourself before
# `make eval PROVIDER=azure`.
eval: ## run the eval harness (MODE=rag LIMIT=10; stub unless PROVIDER is set)
	@if [ "$${PROVIDER:-stub}" = "stub" ]; then uv run hrbot ingest data/corpus; fi
	uv run hrbot eval --mode $(MODE) --set $(EVAL_SET) $(if $(LIMIT),--limit $(LIMIT)) $(if $(SUBSET),--subset $(SUBSET)) $(if $(OUT),--out $(OUT))

# RUNS=N and SERIES=name are required; MODE, EVAL_SET, LIMIT and SUBSET are as for `eval`. Runs
# that the series already has are kept, so an interrupted series continues; FRESH=1 starts it
# again (refused for azure). The stub index is (re)built first, as for `eval`.
eval-series: ## run one mode N times and summarise (RUNS=5 SERIES=name; stub unless PROVIDER is set)
	@if [ -z "$(RUNS)" ] || [ -z "$(SERIES)" ]; then \
	  echo "eval-series: RUNS and SERIES are required, for example: make eval-series MODE=rag RUNS=5 SERIES=rag"; \
	  exit 1; \
	fi
	@if [ "$${PROVIDER:-stub}" = "stub" ]; then uv run hrbot ingest data/corpus; fi
	uv run hrbot eval --mode $(MODE) --set $(EVAL_SET) --runs $(RUNS) --series '$(SERIES)' $(if $(LIMIT),--limit $(LIMIT)) $(if $(SUBSET),--subset $(SUBSET)) $(if $(filter 1,$(FRESH)),--fresh)

DOMAIN_SET ?= eval/sets/domain-v1.jsonl

# Runs the `test` half of the domain set and writes <out>/latest-domain.json (OUT=dir optional).
# Like `make eval`, the stub index is (re)built first and an Azure index is not. Gate the report:
#   uv run python scripts/check_eval.py --domain eval/reports/stub/latest-domain.json \
#     --max-on-topic-refused 0 --max-off-topic-answered 0 --min-off-topic-refused 0.5
domain-check: ## run the HR-domain gate check (stub unless PROVIDER is set)
	@if [ "$${PROVIDER:-stub}" = "stub" ]; then uv run hrbot ingest data/corpus; fi
	uv run hrbot domain-check --set $(DOMAIN_SET) $(if $(OUT),--out $(OUT))

test: ## run the pytest suites
	uv run pytest -q

# Needs the browser once: uv run python -m playwright install --with-deps chromium
test-ui: ## run the browser tests of the page (stub provider, local server, headless Chromium)
	uv run pytest tests/ui -m ui -q

ui-check: ## scan the page's files for HTML sinks, third-party references and size
	uv run python scripts/check_ui.py

lint: ## run ruff and mypy
	uv run ruff check --no-cache .
	uv run mypy

shellcheck: ## ShellCheck over scripts/*.sh (container, pinned by digest)
	@if [ -z "$(wildcard scripts/*.sh)" ]; then echo "shellcheck: no scripts yet"; \
	else docker run --rm -v "$(CURDIR):/mnt" -w /mnt $(SHELLCHECK_IMAGE) $(wildcard scripts/*.sh); fi

# The scanners of CI, from container images pinned by digest (read with
# `docker buildx imagetools inspect <image>:<tag>`). OSV-Scanner and Trivy are the versions CI
# uses; hadolint is the image that hadolint-action v3.5.0 runs.
OSV_IMAGE := ghcr.io/google/osv-scanner:v2.7.0@sha256:4f3b7e2c64b9d38a5febc5a7e4a3dfef1d1362f726dea7a2ef4762b46469fcd0
HADOLINT_IMAGE := ghcr.io/hadolint/hadolint:v2.15.1-debian@sha256:9a3944b7fddcb947d1ffd90829ac1a6e5c30479223358f249d8b96c7d0019e27
TRIVY_IMAGE := aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
TRIVY_FLAGS := --severity HIGH,CRITICAL --exit-code 1

# Every step fails the target (no `-` prefix). The image scan needs hrbot:dev:
#   make ingest && docker build -t hrbot:dev .
scan: gitleaks ## gitleaks, OSV-Scanner, hadolint, Trivy config (infra/) and Trivy image (hrbot:dev)
	docker run --rm -v "$(CURDIR):/src:ro" -w /src $(OSV_IMAGE) scan source --lockfile=uv.lock --config=osv-scanner.toml
	docker run --rm -i $(HADOLINT_IMAGE) hadolint - < Dockerfile
	@if [ -d infra ]; then \
	  docker run --rm -v "$(CURDIR):/src:ro" -w /src $(TRIVY_IMAGE) config $(TRIVY_FLAGS) --ignorefile .trivyignore infra; \
	else echo "scan: no infra/ yet, Trivy config skipped"; fi
	@docker image inspect hrbot:dev >/dev/null 2>&1 || { echo "scan: image hrbot:dev not found; run: make ingest && docker build -t hrbot:dev ."; exit 1; }
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$(CURDIR)/.trivyignore:/.trivyignore:ro" $(TRIVY_IMAGE) image --quiet $(TRIVY_FLAGS) --ignorefile /.trivyignore hrbot:dev
	@echo "scan: ok"

smoke-local: ## local smoke check: stub ingest, start the app, ask one question, stop the app
	bash scripts/smoke_local.sh

# Terraform, for the owner after `az login`. TF_ROOT=platform|app picks the root.
# The state account name carries the suffix that scripts/bootstrap.sh computes from the
# resource group id; the subscription id reaches the provider through ARM_SUBSCRIPTION_ID.
# Neither is written to a file (D-002).
TF_ROOT ?= platform
TF_RG := rg-stf-llm-landing-lab
TF_FALLBACKS = $(shell sed 's/\#.*//' infra/fallbacks.txt | jq -Rcn '[inputs | gsub("\\s"; "") | select(length > 0)]')

# TF_BACKEND=false: no state and no login; enough for `terraform validate`.
tf-init: ## terraform init with the committed lockfile (TF_ROOT=platform|app, TF_BACKEND=false for no state)
	@if [ "$(TF_BACKEND)" = "false" ]; then \
	  terraform -chdir=infra/$(TF_ROOT) init -backend=false -lockfile=readonly -input=false; \
	else \
	  rg_id=$$(az group show --name $(TF_RG) --query id --output tsv) || exit 1; \
	  sfx=$$(printf '%s' "$$rg_id" | sha1sum | cut -c1-6); \
	  terraform -chdir=infra/$(TF_ROOT) init -lockfile=readonly -input=false -reconfigure \
	    -backend-config="storage_account_name=stllmlabtf$$sfx"; \
	fi

# TF_ARGS passes the variables of the app root, for example:
#   make tf-plan TF_ROOT=app TF_ARGS='-var image_digest=sha256:... -var api_app_client_id=...'
tf-plan: ## terraform plan, nothing is applied (TF_ROOT=platform|app, TF_ARGS=...)
	@ARM_SUBSCRIPTION_ID=$$(az account show --query id --output tsv) || exit 1; export ARM_SUBSCRIPTION_ID; \
	terraform -chdir=infra/$(TF_ROOT) plan -input=false -var 'fallbacks=$(TF_FALLBACKS)' $(TF_ARGS)

deploy: ## start the deploy workflow on main (the owner, with gh logged in)
	gh workflow run deploy.yml --ref main

# The owner runs this with their own `az login`. ARGS=--dry-run prints the commands and makes
# no Azure call; without it the script asks for confirmation first.
teardown: ## destroy the Azure resources of this spec (ARGS=--dry-run to preview)
	bash scripts/teardown.sh $(ARGS)

# Runs every command in docs/doctest.yaml (make test, make lint, the stub evals, ...).
# `uv run python scripts/doccheck.py --links-only` checks only the manifest and the links.
doccheck: ## run the documented commands, check the links and the generated results chapter
	uv run python scripts/doccheck.py
	uv run python scripts/gen_results.py --check
