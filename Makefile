.PHONY: help setup check check-server check-worker check-web journeys breaks speed platform api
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
	cd server && uv run ruff check ../checks && uv run ruff format --check ../checks
	cd server && uv run manage.py makemigrations --check --dry-run && uv run pytest -n auto --cov

check-worker:
	cd worker && uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run lint-imports
	cd worker && uv run pytest --cov

check-web:
	cd web && pnpm run check

journeys: ## Go through whole surveys in a real browser. Needs PostgreSQL and Chromium
	cd web && pnpm run build && pnpm run size && pnpm exec playwright test

breaks: ## Break every promise on purpose. Its tests must notice. Needs PostgreSQL and Chromium
	server/.venv/bin/python checks/breaks.py $(ONLY)

speed: ## Let 200 people answer at once. Needs PostgreSQL
	python3 checks/speed.py --database wellspace_speed

platform: ## Start the packaged platform, use it, lose it, and restore it. Needs Docker
	COMPOSE_PROJECT_NAME=wellspace-check docker compose up --detach --build
	COMPOSE_PROJECT_NAME=wellspace-check python3 checks/whole_platform.py
	COMPOSE_PROJECT_NAME=wellspace-check docker compose down --volumes

api: ## Describe the server's interface and make the web apps' types from it
	cd server && uv run manage.py describe_api
	cd web && pnpm run api
