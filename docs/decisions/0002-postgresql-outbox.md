# ADR 0002: PostgreSQL transactional outbox

- Status: accepted
- Date: 2026-07-08

## Context

Notifications, provider messages, transcription, and rules require retryable asynchronous work, but Redis and a broker are not justified for the demonstration MVP.

## Decision

Store outbox events in PostgreSQL in the same transaction as domain changes. Claim rows with locking and `FOR UPDATE SKIP LOCKED`, then apply exponential backoff, jitter, attempt limits, and a dead-letter status.

## Consequences

The database remains the only required stateful service. Delivery is at-least-once, so handlers and provider adapters must be idempotent. High-throughput workloads may eventually justify a dedicated broker after measurement.
