#!/usr/bin/env sh
set -eu

(cd apps/api && uv run --extra dev ruff check src tests alembic && uv run --extra dev mypy src/poultry_fieldops && env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --extra dev python -m pytest -p pytest_asyncio.plugin)
(cd apps/web && npm run lint && npm run typecheck && npm run test && npm run build)
