# Changelog

## 0.4.0 — Farm worker and technician alignment

### Added

- role-specific navigation for farm workers and field technicians;
- dedicated farm-worker weighing flow;
- silo layer registration and estimated stock conversion;
- consolidated technician portfolio indicators;
- problem reporting with controlled subjects and no worker-selected urgency;
- worker heartbeat health check;
- tests for explicit zero records, role restrictions, silo layers, and occurrence input.

### Changed

- daily record reduced to mortality and culls;
- weight registration restricted to farm workers and administrators;
- transport mortality separated from post-placement mortality;
- viability removed from the operational interface;
- flock page terminology changed to identification and origin;
- weighing activities now identify the farm worker as executor and the technician as supervisor;
- internal schedule and calculation codes removed from operational screens;
- analytics limited to data currently collected by the product;
- backend and frontend package versions updated to `0.4.0`.

### Fixed

- timezone mismatch when estimating feed duration from SQLite timestamps;
- false unhealthy status on the worker container;
- ambiguous WhatsApp feed quantity no longer interpreted as daily consumption;
- stale occurrence categories removed from the current workflow.

### Database

- migration `e6f1a2b3c4d5` adds silo layer count, visual stock fields, activity execution role, and all-day activity support.
