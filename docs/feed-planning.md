# Feed stock and future planning

The current release does not require daily feed-consumption entries. The farm worker records only events that can be observed reliably:

- feed delivery received;
- estimated silo stock in kilograms;
- visible silo layer.

The technician uses these updates to monitor stock and decide the feed type, quantity, and required delivery date for a formal request.

## Current flow

```mermaid
flowchart LR
    Delivery[Worker records feed arrival] --> History[Delivery history]
    Layer[Worker reports silo layer] --> Estimate[Estimated stock]
    Weight[Worker reports estimated kilograms] --> Estimate
    History --> Status[Current feed status]
    Estimate --> Status
    Status --> Decision[Technician reviews need]
    Decision --> Request[Technician records formal request]
    Request --> Scheduled[Delivery scheduled]
    Scheduled --> Delivery
```

A logistics user is deliberately not modeled in the current release. The request records the agreement reached outside the platform without inventing an unvalidated factory workflow.

## Data quality

Every stock snapshot retains:

- measurement method;
- nominal silo capacity;
- configured layer count;
- original layer or kilogram input;
- derived quantity, when applicable;
- author and timestamp.

A visual layer is always labeled as an estimate. The current conversion divides the registered nominal capacity by the configured number of layers. Per-silo calibration remains a future improvement.

## Depletion estimate

When sufficient stock history exists, the platform may calculate:

```text
previous stock
+ deliveries in the interval
- current stock
= estimated consumption in the interval
```

```text
estimated consumption
÷ elapsed days
= estimated daily consumption
```

```text
current stock
÷ estimated daily consumption
= estimated remaining days
```

The interface must show that the result is estimated and identify the records used. No estimate is shown when the history is insufficient or inconsistent.

## Future feed requirement calculator

A later calculator may use validated reference data:

```text
estimated live birds
× expected consumption by age
× coverage period
- current stock
- scheduled deliveries
= projected requirement
```

Before production use, the organization must validate reference programs, units, phase changes, tolerances, and the approval flow with the responsible field and logistics professionals.
