# Alerts and prioritization

Alerts exist to order operational attention. A routine record should not produce unnecessary messages.

## Initial rule groups

- sudden mortality increase;
- mortality above a configured absolute threshold;
- cumulative mortality threshold;
- missing daily record;
- overdue weighing;
- overdue necropsy;
- overdue swab collection;
- urgent occurrence without response;
- feed stock below threshold;
- feed request awaiting review;
- overdue visit or follow-up;
- overdue sanitary downtime task;
- inconsistent flock count;
- suspected duplicate record.

## Explainability

Every alert must expose:

- affected farm and flock;
- current value;
- reference value;
- rule or schedule that triggered it;
- source data;
- creation time;
- owner;
- required follow-up;
- acknowledgement and resolution history.

Example:

```text
Mortality attention
Today: 18 birds
Recent three-day average: 6 birds
Variation: 200%
Rule: current value greater than twice the recent average
```

## Event flow

```mermaid
sequenceDiagram
    participant Record
    participant Outbox
    participant Evaluator
    participant DB
    participant Notification
    participant User

    Record->>Outbox: Commit evaluation event
    Outbox->>Evaluator: Process confirmed data
    Evaluator->>DB: Read scoped history and rule version
    Evaluator->>DB: Create deduplicated alert
    Evaluator->>Notification: Resolve authorized recipients
    Notification-->>User: In-app, push, WhatsApp, or digest
    User->>DB: Acknowledge, act, or resolve
```

Rules are versioned and organization-scoped. Domain or regulatory thresholds must be validated before real use. The platform does not send reports to external agencies automatically.
