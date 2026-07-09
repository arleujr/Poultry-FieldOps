.PHONY: up down logs migrate seed test lint typecheck build check clean

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f api worker web

migrate:
	docker compose run --rm migrate

seed:
	docker compose run --rm api poultry-fieldops-seed

test:
	cd apps/api && env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --extra dev python -m pytest -p pytest_asyncio.plugin
	cd apps/web && npm run test

lint:
	cd apps/api && uv run --extra dev ruff check src tests alembic
	cd apps/web && npm run lint

typecheck:
	cd apps/api && uv run --extra dev mypy src/poultry_fieldops
	cd apps/web && npm run typecheck

build:
	cd apps/web && npm run build
	docker compose build

check: lint typecheck test build

clean:
	rm -rf apps/api/.mypy_cache apps/api/.pytest_cache apps/api/.ruff_cache
	rm -rf apps/web/dist apps/web/coverage apps/web/playwright-report apps/web/test-results
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
