# Architecture

## Goals

The architecture prioritizes domain clarity, tenant isolation, auditability, offline operation, and a deployment model that a small team can maintain. The first production shape is a modular monolith rather than a distributed system.

## Runtime topology

```mermaid
flowchart LR
    WORKER_USER[Farm worker] --> PWA[Vue 3 PWA]
    TECH[Field technician] --> PWA
    MANAGER[Team manager] --> PWA
    META[Meta WhatsApp Business Platform] --> API[FastAPI application]
    PWA --> API
    API --> PG[(PostgreSQL)]
    API --> STORAGE[Object storage]
    API --> OUTBOX[(Transactional outbox)]
    OUTBOX --> JOB[Worker process]
    JOB --> PG
    JOB --> META
```

The API and worker are separate processes built from the same Python package. They share the same domain model and use cases. PostgreSQL is the source of truth.

## Backend modules

The main broiler operations module is `field_operations`. It coordinates:

- organization, team, and assignment scopes;
- farms, poultry houses, and flock passports;
- live flock indicators and timeline;
- weight measurements and growth calculations;
- feed deliveries, stock snapshots, and requests;
- technical diary, visits, and scheduled activities;
- necropsies, swab collections, and medication records;
- withdrawal, closeout, and sanitary downtime.

Supporting modules provide:

- authentication and refresh-token rotation;
- daily records and auditable revisions;
- occurrences and media;
- WhatsApp adapters and conversation state;
- alerts and notifications;
- transactional outbox and retries;
- audit logs and data provenance.

## Transaction boundaries

Synchronous operations that must remain consistent are written in one database transaction. For example, confirming a daily record may also create an audit entry and an outbox event before commit.

External delivery is not performed inside the request transaction. The worker claims outbox rows using row locking, processes them, and records retry or dead-letter status.

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant DB as PostgreSQL
    participant Worker
    participant Provider

    Client->>API: Confirm operation
    API->>DB: Write domain data, audit, and outbox
    DB-->>API: Commit
    API-->>Client: Confirmed response
    Worker->>DB: Claim pending event
    Worker->>Provider: Deliver or process
    Worker->>DB: Mark success or retry
```

## Multi-tenancy and authorization

Every protected request starts with authenticated identity and organization scope. Additional restrictions are applied by team, role, and explicit farm assignment. Frontend route visibility is not treated as authorization.

```mermaid
flowchart TD
    Request --> Token[Validate token]
    Token --> Org[Resolve organization]
    Org --> Role[Check role]
    Role --> Team[Check managed team]
    Team --> Assignment[Check farm or flock assignment]
    Assignment --> UseCase[Execute use case]
    UseCase --> Audit[Record significant action]
```

## Offline model

The PWA stores drafts and queued operations in IndexedDB. Each queued write has a client-generated identifier and idempotency key. The server remains authoritative after synchronization.

```mermaid
sequenceDiagram
    participant User
    participant PWA
    participant IDB as IndexedDB
    participant API

    User->>PWA: Confirm record while offline
    PWA->>IDB: Save queued operation
    PWA-->>User: Pending synchronization
    PWA->>API: Retry when online
    API->>API: Enforce idempotency
    API-->>PWA: Created or already processed
    PWA->>IDB: Remove queue item
```

## Why a modular monolith

The expected initial workload—hundreds or thousands of farms producing aggregated flock events—is well within PostgreSQL and a horizontally scalable FastAPI deployment. A modular monolith keeps transactions, testing, debugging, and deployments understandable while the domain is still evolving.

A module should be extracted into an independent service only after measurements show a need such as independent scaling, a different reliability boundary, or separate ownership by another team.

## Why Redis is not required initially

The current system uses PostgreSQL for durable outbox events, retries, idempotency records, locks, and audit history. Adding Redis before a measured cache or queue bottleneck would create another operational dependency without improving the core workflows. Redis remains a possible later addition for measured caching, distributed rate limiting, or very high queue throughput.

## Real-time updates

Server-Sent Events are used for important browser updates, with polling as a fallback. Loss of the real-time connection does not prevent normal API use.

## Deployment modes

- **Local demonstration:** Docker Compose starts PostgreSQL, MinIO, migrations, API, worker, and web application.
- **Local development:** infrastructure runs in Docker while FastAPI, worker, and Vite run directly with reload.
- **Hosted demonstration:** static frontend, containerized API/worker, managed PostgreSQL, and S3-compatible storage.
