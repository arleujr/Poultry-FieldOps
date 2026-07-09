# ADR 0004: Flock as the operational lifecycle aggregate

- Status: accepted
- Date: 2026-07-08

## Context

Paper records group identity, mortality, weighing, feed, technical activities, withdrawal, and closeout around the same flock. Modeling these events as unrelated forms would make the farm history difficult to understand and would weaken future analytics.

## Decision

Use the broiler flock as the principal operational aggregate. Events remain normalized in their own tables, but every applicable record carries the flock reference and appears in one chronological timeline. The poultry house controls the transition from active flock to inter-flock preparation.

## Consequences

Technicians can open one flock and understand its complete state. Derived metrics have a stable data boundary. Future production modules, such as breeders, must define their own lifecycle aggregates instead of overloading the broiler flock model.
