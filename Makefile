.PHONY: help setup check check-server check-worker check-web api dev
export WELLSPACE_DEBUG ?= 1

help: ## Show this list
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "%-14s %s\n", $$1, $$2}'

setup: ## Install everything needed to work on the code
	cd server && uv sync
	cd worker && uv sync
	cd web && pnpm install

check: ## Run every check, all three parts at once
	$(MAKE) -j3 --output-sync=target check-server check-worker check-web

check-server:
	cd server && uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run lint-imports
	cd server && uv run manage.py makemigrations --check --dry-run && uv run pytest -n auto --cov

check-worker:
	cd worker && uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run lint-imports
	cd worker && uv run pytest --cov

check-web:
	cd web && pnpm run check

api: ## Describe the server's interface and make the web apps' types from it
	cd server && uv run manage.py describe_api
	cd web && pnpm run api
