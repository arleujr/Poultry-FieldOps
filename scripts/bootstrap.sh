#!/usr/bin/env sh
set -eu

[ -f .env ] || cp .env.example .env
docker compose up --build -d postgres minio minio-init
docker compose run --rm migrate
docker compose run --rm api poultry-fieldops-seed
docker compose up -d api worker web

echo "Application: http://localhost:5173"
echo "API documentation: http://localhost:8000/docs"
echo "MinIO console: http://localhost:9001"
