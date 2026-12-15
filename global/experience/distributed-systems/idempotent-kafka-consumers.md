# Idempotent Kafka consumers

- **validationStatus:** VERIFIED
- **tags:** kafka, messaging, ordering, idempotency

## Problem
At-least-once delivery duplicates messages; ordering is per-partition only.

## Failure scenario
Consumer commits offset after processing but crashes before side effect is durable; redelivery creates duplicate shipment.

## Root cause
Assuming effectively-once without deduplication storage.

## Recommended solution
Store processed `(topic, partition, offset)` or business idempotency keys in the datastore with the side effect in one transaction.

## Implementation guidance
- Choose partition key to preserve required ordering (e.g. `orderId`).
- Keep handlers pure; push side effects behind idempotent upserts.
- DLQ poison messages after bounded retries with alert.

## Trade-offs
Extra storage and schema design; stricter key design constraints.

## When not to use
Telemetry streams where duplicates are statistically acceptable.

## Verification scenarios
Replay partition from offset N — final state unchanged.

## References
- Kafka documentation: semantics, consumer configs
- Internal ADR pattern for idempotency keys

## Confidence
High.