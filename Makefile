.PHONY: help setup check pull-request record check-rules check-server check-worker check-web journeys breaks speed faults platform api
export WELLSPACE_DEBUG ?= 1

help: ## Show this list
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "%-14s %s\n", $$1, $$2}'

setup: ## Install everything needed to work on the code
	cd server && uv sync
	cd worker && uv sync
	cd web && pnpm install

check: ## Run every check, all parts at once
	$(MAKE) -j4 --output-sync=target check-rules check-server check-worker check-web

check-server:
	cd server && uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run lint-imports
	cd server && uv run manage.py makemigrations --check --dry-run
	cd server && uv run pytest -n auto --cov --cov-report=term --cov-report=json
	python3 checks/limits.py server
	server/.venv/bin/python checks/licences.py

check-worker:
	cd worker && uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run lint-imports
	cd worker && uv run pytest --cov --cov-report=term --cov-report=json
	python3 checks/limits.py worker
	worker/.venv/bin/python checks/licences.py

check-web:
	cd web && pnpm run check
	python3 checks/limits.py web
	cd web && pnpm licenses list --json --prod | python3 ../checks/licences.py --web

check-rules: ## Test the checks themselves, and the limits every file keeps
	cd server && uv run ruff check ../checks && uv run ruff format --check ../checks
	cd server && uv run ruff check --config ../checks/ruff.toml ../scripts && uv run ruff format --check --config ../checks/ruff.toml ../scripts
	cd server && uv run pytest -c ../checks/pytest.ini --rootdir ../checks ../checks
	python3 checks/limits.py code

BASE ?= origin/main
pull-request: ## Check this branch as a whole against BASE. Needs PostgreSQL and both browsers of `make journeys`
	server/.venv/bin/python checks/pull_request.py $(BASE)

record: ## After `make check`: write down which old files now keep more of the limits
	for part in code server worker web; do python3 checks/limits.py $$part --record; done

journeys: ## Go through whole surveys in Chromium and in Safari's engine. Needs PostgreSQL
	cd web && pnpm run build && pnpm run size && pnpm exec playwright test

breaks: ## Break every promise on purpose. Its tests must notice. Needs PostgreSQL
	server/.venv/bin/python checks/breaks.py $(ONLY)

faults: ## Put small faults into the changed lines. Tests must notice. Needs PostgreSQL
	server/.venv/bin/python checks/faults.py $(BASE) $(if $(PART),--part $(PART)) $(if $(ONLY),--only $(ONLY))

speed: ## Let 200 people answer at once. Needs PostgreSQL
	python3 checks/speed.py --database wellspace_speed

platform: ## Start the packaged platform, use it, lose it, and restore it. Needs Docker
	COMPOSE_PROJECT_NAME=wellspace-check docker compose up --detach --build
	COMPOSE_PROJECT_NAME=wellspace-check python3 checks/whole_platform.py
	COMPOSE_PROJECT_NAME=wellspace-check docker compose down --volumes

api: ## Describe the server's interface and make the web apps' types from it
	cd server && uv run manage.py describe_api
	cd web && pnpm run api
