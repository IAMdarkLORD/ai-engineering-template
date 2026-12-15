# Transactional outbox for reliable side effects

- **validationStatus:** VERIFIED
- **tags:** messaging, postgres, reliability, payments

## Problem
A service must update domain state and notify other systems, but publishing to a message broker inside the same request can succeed while the DB transaction rolls back (or vice versa).

## Failure scenario
Payment is charged in PostgreSQL, but the crash occurs before the Kafka publish. Downstream fulfillment never runs. Retrying the HTTP request double-charges unless idempotency protects the write path.

## Root cause
Two-phase side effects without a single atomic commit boundary across DB and broker.

## Recommended solution
Write outbound messages to an `outbox` table in the **same** database transaction as the domain change. A separate relay (poll or CDC) publishes to the broker and marks rows sent.

## Implementation guidance
- Unique `(aggregate_id, event_type, idempotency_key)` on outbox rows.
- Relay processes with `FOR UPDATE SKIP LOCKED` and exponential backoff on broker errors.
- Consumers remain idempotent; use keys in headers for deduplication windows.

## Trade-offs
- Extra table and relay operational overhead.
- Slight publish latency vs in-process publish.

## When not to use
Fire-and-forget analytics where loss is acceptable, or when the broker supports XA transactions your team will operate (rare).

## Verification scenarios
- Kill the app after commit but before relay — event eventually publishes exactly once to consumers (with idempotent handling).
- Duplicate relay delivery does not duplicate side effects.

## References
- Microservices.io pattern: Transactional outbox
- Chris Richardson, *Microservices Patterns* (2018)

## Confidence
High for PostgreSQL + at-least-once brokers when idempotent consumers are enforced.