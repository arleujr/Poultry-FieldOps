# Notifications

The notification subsystem separates alert creation from recipient resolution and delivery. An alert can create one or more user-targeted notifications without coupling the rule engine to WhatsApp or browser-push APIs.

## Orchestration flow

```mermaid
flowchart TD
    Event[Domain or alert event] --> Orchestrator[NotificationOrchestrator]
    Orchestrator --> Scope[Resolve organization, team, farm, role, assignment]
    Scope --> Preferences[Apply user preferences]
    Preferences --> Policy{Severity policy}
    Policy --> InApp[Persist in-app notification]
    Policy --> Push[Web Push outbox event]
    Policy --> WA[WhatsApp outbox event]
    Policy --> Digest[Digest bucket]
    InApp --> Dedup[Deduplication key]
    Push --> Attempts[Attempt and delivery records]
    WA --> Attempts
    Digest --> Attempts
    Attempts --> Read[Read / acknowledged / resolved timestamps]
```

## Anti-spam behavior

Routine records do not emit a WhatsApp message for every submission. Immediate delivery is reserved for configured critical or high-severity conditions. Attention and informational events can remain in-app or join a digest.

Empty digests are not sent. Deduplication keys prevent repeated notifications for the same alert, recipient, category, and lifecycle stage.

## Web Push

`PushNotificationProvider` has fake and VAPID/Web Push implementations. Subscriptions belong to one authorized user and organization, can be revoked, and are not required to use the application. Browser permission is requested only after an explicit user action.

## Digest lifecycle

The outbox worker schedules digest-generation events from configured local-time slots. `OperationalDigestService` composes a role-scoped summary, persists the source metrics, and creates one deduplicated in-app digest notification. Empty summaries are discarded. The notification delivery event uses the same retry and dead-letter behavior as other channels.
