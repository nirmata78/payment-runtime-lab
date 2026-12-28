.DEFAULT_GOAL := help
VENV := .venv-docs
VACUUM_VERSION := v0.44.0
VACUUM := bin/vacuum-$(VACUUM_VERSION)
COMPOSE := docker compose -f deploy/compose.yaml

.PHONY: help up down verify-contract verify-docs docs-serve

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

up: ## Start PostgreSQL and wait until it is healthy
	$(COMPOSE) up --detach --wait

down: ## Stop PostgreSQL and delete its data
	$(COMPOSE) down --volumes

$(VACUUM):
	GOBIN=$(CURDIR)/bin go install github.com/daveshanley/vacuum@$(VACUUM_VERSION)
	mv bin/vacuum $@

verify-contract: $(VACUUM) ## Lint the OpenAPI contract, its examples and the PRD's answer tables
	$(VACUUM) lint -d -b --no-clip --no-update-check --remote=false -n warn -r api/vacuum-rules.yaml api/v1/openapi.yaml

$(VENV)/.installed: docs/requirements.txt
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install -q -r docs/requirements.txt
	touch $@

verify-docs: $(VENV)/.installed ## Build the docs site and check the index; fail on a broken link or an unlisted page
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -q -s scripts
	python3 scripts/check_docs.py
	$(VENV)/bin/mkdocs build --strict

docs-serve: $(VENV)/.installed ## Serve the docs at http://127.0.0.1:8000
	$(VENV)/bin/mkdocs serve
