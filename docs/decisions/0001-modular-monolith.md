# ADR 0001: Modular monolith

- Status: accepted
- Date: 2026-07-08

## Context

The MVP requires many related workflows but has one team, one source of truth, shared authorization, strong transactions, and a free demonstration topology.

## Decision

Use one deployable backend package organized by domain modules and one PostgreSQL database. Run the API and worker as separate processes from the same image where resources allow.

## Consequences

Cross-module invariants can share transactions and audit data. Deployment and local development remain simple. Module boundaries must be enforced by package structure and service interfaces rather than network boundaries. Independent scaling is deferred until measurements justify it.
