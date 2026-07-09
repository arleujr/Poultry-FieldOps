# Manual test plan

This plan validates the current product scope without testing the intentionally limited manager workflow in depth.

## 1. Farm worker

Sign in with:

```text
worker@example.com
FieldOpsDemo!2026
```

### Daily record

1. Open **Registro de hoje**.
2. Select the assigned flock.
3. Record mortality and culls.
4. Submit an explicit zero in a second valid test date when appropriate.
5. Confirm that the saved record appears in the flock history.
6. Confirm that no feed, water, weight, or problem-report field appears in this flow.

### Weight measurement

1. Open **Pesagem**.
2. Select the flock.
3. Enter sample size and average weight.
4. Save the measurement.
5. Confirm that the latest weight and growth indicators update.

### Feed

1. Open **Ração**.
2. Register a feed delivery.
3. Update the silo by visible layer.
4. Confirm that the resulting kilogram value is labeled as an estimate.
5. Update the silo by estimated kilograms.
6. Confirm that no daily feed-consumption field is requested.

### Problem report

1. Open **Informar problema**.
2. Select one of: Aves, Ração, Equipamento, or Outro.
3. Describe only what was observed.
4. Add a photo or audio file when available.
5. Submit the report.
6. Confirm that no urgency or severity question is shown.

## 2. Field technician

Sign in with:

```text
technician@example.com
FieldOpsDemo!2026
```

### Command center

1. Review assigned farms, active flocks, and estimated live birds.
2. Review cumulative mortality and culls across active flocks.
3. Confirm that oldest, youngest, and heaviest flocks are displayed.
4. Open a priority flock.

### Farm and flock

1. Open **Minhas granjas**.
2. Select a farm and active flock.
3. Review identification, origin, daily records, weighing, feed, reports, activities, and timeline.
4. Confirm that transport mortality is separate from flock mortality.

### Agenda

1. Open **Agenda**.
2. Find a worker weighing task.
3. Confirm that the technician can monitor or reschedule it but cannot complete the routine weighing as its executor.
4. Complete a technician-owned activity with a reason and completion note.
5. Review the activity history.

### Feed request

1. Open **Ração**.
2. Review latest stock and data quality.
3. Create or advance a formal feed request as the technician.
4. Program a delivery and inspect its history.

### Occurrence response

1. Open **Ocorrências**.
2. Select a report from a farm worker.
3. Assume the follow-up.
4. Send a response.
5. Conclude or reopen the report.

## 3. Manager boundary

Sign in with:

```text
manager@example.com
FieldOpsDemo!2026
```

Confirm only that the limited team summary is available and tenant-scoped. Detailed reports, documents, productivity analysis, and management workflows are not part of the validated scope yet.
