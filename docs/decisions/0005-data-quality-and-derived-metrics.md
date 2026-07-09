# ADR 0005: Explicit data quality for derived metrics

- Status: accepted
- Date: 2026-07-08

## Context

Feed stock, consumption, live-bird count, and feed conversion may combine measured, estimated, missing, or corrected values. Displaying all numbers as equally certain would mislead field decisions and make future model training unreliable.

## Decision

Store source records separately from derived metrics and attach quality status, formula profile, calculation time, and source references. The API and interface distinguish missing values, recorded zero, estimated values, confirmed values, and corrected values.

## Consequences

Users can understand how a number was produced. Calculations using estimated inputs remain explicitly estimated. Analytics and future machine-learning work receive traceable labels rather than silently mixed data.
