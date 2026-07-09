# Troubleshooting

## Alembic cannot import `Column`

The backend image pins SQLAlchemy and Alembic to the versions recorded in the project and validates their imports during the image build. Rebuild the backend images without cache:

```bash
docker compose down --remove-orphans
docker compose build --no-cache --pull migrate api worker
docker compose up -d
```

Inspect the installed versions when necessary:

```bash
docker compose run --rm --entrypoint python migrate -c "import alembic, sqlalchemy; from sqlalchemy.sql.schema import Column; print(alembic.__version__, sqlalchemy.__version__, Column)"
```

## Compose reports `no such service`

Use the service names declared in `docker-compose.yml`:

```text
postgres
minio
minio-init
migrate
api
worker
web
```

Generated names such as `poultry-fieldops-v2-migrate-1` are container names. Use `docker compose logs migrate` for the service or `docker logs poultry-fieldops-v2-migrate-1` for that exact container.
