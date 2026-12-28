.DEFAULT_GOAL := help
VENV := .venv-docs

.PHONY: help verify-docs docs-serve

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

$(VENV)/.installed: docs/requirements.txt
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install -q -r docs/requirements.txt
	touch $@

verify-docs: $(VENV)/.installed ## Build the docs site; fail on a broken link or anchor
	$(VENV)/bin/mkdocs build --strict

docs-serve: $(VENV)/.installed ## Serve the docs at http://127.0.0.1:8000
	$(VENV)/bin/mkdocs serve
