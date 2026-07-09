# Feed operations

## Worker flow

The farm worker records feed only when relevant:

- when a delivery arrives;
- when the silo level is checked;
- when the technician requests an update.

No daily feed-consumption entry is required.

Stock may be entered as:

- estimated kilograms;
- a visible silo layer.

Layer-based values are estimates derived from nominal capacity and configured layer count.

## Technician flow

The technician:

- monitors latest stock updates;
- sees stale or low-stock information;
- checks estimated depletion only when sufficient history exists;
- determines feed type, quantity, and requested date;
- records the formal request agreed with logistics;
- follows delivery status.

A logistics user is not modeled in the current release.

## Data quality

Every stock snapshot identifies its method:

- `VISUAL_LAYER`;
- `ESTIMATED_KG`;
- `MEASURED`;
- `SENSOR`.

The UI labels estimates explicitly.
