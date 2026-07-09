#!/usr/bin/env sh
set -eu
alembic upgrade head
poultry-fieldops-worker &
worker_pid=$!
trap 'kill "$worker_pid" 2>/dev/null || true' EXIT INT TERM
exec poultry-fieldops-api
