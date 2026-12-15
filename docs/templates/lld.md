# Low-Level Design: <Component / Module>

Machine-readable metadata **must** be JSON frontmatter (do not rely on prose for validation):

```
---
{"componentId":"<baseline-componentId>","baselineVersion":"<semver>","ownsEntities":["EntityName"]}
---
```

Validate with `python3 scripts/engineering/cli.py validate --project . --target lld`.

| HLD link | | Status | | Owner | |
|---|---|---|---|---|---|

## 1. Responsibility and boundaries
What it owns (data, invariants), what it must not do, upstream/downstream contracts.

## 2. Module / package structure
```
<module>/
  api/            controllers, request/response DTOs
  application/    use cases, transactions, ports
  domain/         aggregates, value objects, domain events, policies
  infrastructure/ repositories, messaging, external clients
```

## 3. Domain model
```mermaid
classDiagram
  class Order {
    +UUID id
    +OrderStatus status
    +place()
    +cancel()
  }
```
Invariants: …

## 4. API contract
OpenAPI / proto excerpt; errors (RFC 9457); idempotency; pagination; authz rule per operation.

## 5. Persistence
DDL, indexes (with the query each serves), constraints encoding invariants, migration plan
(expand/contract), data volume and growth.

## 6. Concurrency and consistency
Locking strategy, isolation level, idempotency keys, race conditions considered and how they are prevented.

## 7. Messaging (if any)
Topics/queues, keys (ordering), schemas and versioning, retry/DLQ, consumer idempotency.

## 8. Error handling and resilience
Timeouts, retries (which calls, backoff), circuit breakers, fallbacks.

## 9. Observability
Metrics (names, labels), spans, log events, alerts.

## 10. Security
Authz checks, input validation, sensitive fields, audit events.

## 11. Test plan
| Behaviour / AC | Test level | Test name |
|---|---|---|

## 12. Open questions
