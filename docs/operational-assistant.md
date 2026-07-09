# Operational Assistant

The Operational Assistant is a role-scoped operational secretary available through the PWA and the WhatsApp channel. It is not an unrestricted database agent.

## Controlled query flow

```mermaid
flowchart LR
    Input[User message] --> Identity[Authenticated identity]
    Identity --> Scope[Organization, team, role, assignments]
    Scope --> Extract[Deterministic intent extraction]
    Extract --> Validate[Strict parameters]
    Validate --> Handler{Registered handler}
    Handler -->|Read| Query[Parameterized SQLAlchemy query]
    Handler -->|Mutation| Confirm[Confirmation required]
    Query --> Compose[Deterministic response composition]
    Confirm --> Compose
    Compose --> Audit[Audit record]
    Audit --> Output[App or WhatsApp response]
```

A language-model provider may be used to produce the same structured intent schema when deterministic extraction is insufficient. It never receives database credentials and never returns executable SQL.

## Initial intent registry

Read handlers include daily summary, missing records, open or critical alerts, open occurrences, farm/house/flock status, mortality, feed stock, pending visits, unanswered help requests, last record, record status, and occurrence status.

Action intents such as acknowledging an alert, requesting information, creating a task, scheduling a visit, starting a record, or opening an occurrence are represented as controlled actions and require confirmation before mutation.

## Confirmed actions

`acknowledge_alert`, `schedule_visit`, and `create_task` are executed only through registered domain services after an explicit confirmation payload. The assistant cannot bypass role checks, farm scope, audit logging, or notification rules.

## Automatic digests

The worker checks configurable local-time slots for morning, midday, evening, and weekly summaries. Each user is evaluated in the timezone stored on the user profile. Scheduling creates an idempotent outbox event; generation is skipped when there is no operational content, and repeated checks cannot create duplicate notifications.

Configuration keys:

- `DIGEST_SCHEDULER_ENABLED`;
- `DIGEST_SCHEDULER_CHECK_SECONDS`;
- `DIGEST_MORNING_HOUR`;
- `DIGEST_MIDDAY_HOUR`;
- `DIGEST_EVENING_HOUR`;
- `DIGEST_WEEKLY_WEEKDAY` (`0` is Monday).

## Provider outage

When no language-model provider is configured:

- deterministic intents continue to work;
- unsupported wording receives a transparent clarification response;
- no operational data is lost;
- no invented facts are added to summaries.

## Safety boundaries

The assistant must not diagnose disease, recommend medication, prescribe treatment, alter diets, modify feeding programs, notify external authorities, bypass authorization, or transform missing values into observed values.
