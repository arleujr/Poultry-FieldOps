# Deployment

## Local demonstration

Docker Compose starts:

- PostgreSQL;
- MinIO and bucket initialization;
- Alembic migrations;
- FastAPI API;
- worker;
- compiled Vue PWA served by Nginx.

```bash
cp .env.example .env
docker compose up --build -d
docker compose run --rm api poultry-fieldops-seed
```

## Local development

Use Docker for PostgreSQL and MinIO, then run FastAPI, worker, and Vite directly for reload and visible logs. Exact commands are documented in the root README.

## Hosted demonstration topology

```text
Static frontend hosting
        |
        v
Containerized FastAPI API ---- Managed PostgreSQL
        |                    \
        |                     S3-compatible object storage
        v
Worker process ---- Meta WhatsApp Business Platform
```

The API and worker may run as separate services. A low-cost demonstration may combine them, but a durable deployment should keep background processing independently restartable.

## Required configuration groups

- database URL;
- access and refresh token secrets;
- allowed frontend origins;
- storage provider and credentials;
- WhatsApp provider and Meta credentials;
- VAPID keys for browser push, when enabled;
- logging and environment settings.

Secrets must be stored in the hosting platform’s secret manager and never committed.

## Database release process

1. Back up the target database.
2. Build the exact application revision.
3. Run `alembic upgrade head` as a release task.
4. Start API and worker instances.
5. Verify readiness and critical flows.
6. Roll back the application revision if health checks fail; database downgrade requires an explicit reviewed plan.

## Storage

Local development uses MinIO. Hosted deployments use private S3-compatible buckets. Uploaded files require MIME and signature validation, organization-scoped authorization, and expiring signed URLs.

## Demonstration limitations

A public portfolio environment should:

- use only fictional data;
- restrict destructive administration;
- reset demonstration data periodically;
- display that it is a demonstration environment;
- keep external provider quotas and sleeping instances out of critical expectations;
- avoid real farm, employee, sanitary, or company information.

Hosting plans and quotas change. Validate current limits directly with the selected providers before deployment.
