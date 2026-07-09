# Domain model

## Core hierarchy

```text
Organization
└── Team
    ├── Technician
    └── Farms
        ├── Farm workers
        └── Poultry houses
            └── Flocks
```

## Main entities

### Organization and access

- `Organization`
- `Team`
- `User`
- `Role`
- `UserRole`
- `UserFarmAssignment`
- `TechnicianFarmAssignment`

### Farm and flock

- `Farm`
- `PoultryHouse`
- `Flock`
- `FlockWithdrawal`
- `FlockCloseout`
- `InterFlockPeriod`
- `InterFlockTask`

### Worker records

- `DailyRecord`
- `DailyRecordRevision`
- `WeightMeasurement`
- `Occurrence`
- `OccurrenceComment`
- `OccurrenceMedia`

### Feed

- `Silo`
- `FeedType`
- `FeedDelivery`
- `FeedStockSnapshot`
- `FeedRequest`
- `FeedRequestStatusHistory`

### Technical work

- `ScheduledActivity`
- `ScheduledActivityHistory`
- `TechnicalDiaryEntry`
- `TechnicalVisit`
- `Necropsy`
- `NecropsyFinding`
- `SwabCollection`
- `MedicationRecord`

### Platform support

- `InboundMessage`
- `OutboundMessage`
- `Conversation`
- `MessageExtraction`
- `Alert`
- `Notification`
- `OutboxEvent`
- `AuditLog`
- `MediaObject`

## Important rules

1. A poultry house has at most one active flock.
2. A confirmed daily record is unique by flock, house, and date.
3. Daily records contain only mortality and culls.
4. Recorded zero and missing record are different states.
5. Flock age is derived from placement date.
6. Mortality after placement is separate from transport mortality.
7. Weight measurements are registered by the farm worker in the current workflow.
8. A silo-layer stock value is estimated and retains the selected layer.
9. Feed requests are created by technical roles.
10. Workers do not assign occurrence severity.
11. Corrections and state transitions create audit history.
12. Every operational query is restricted by organization and assignment scope.
