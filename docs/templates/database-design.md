# Database Design: <Bounded context / service>

## 1. Store choice and justification
Engine + version, why (link ADR), consistency and transaction needs.

## 2. Entity-relationship model
```mermaid
erDiagram
  ACCOUNT ||--o{ ORDER : places
  ORDER { uuid id PK
          uuid account_id FK
          text status
          bigint total_minor
          int version
          timestamptz created_at }
```

## 3. Tables
### <table>
| Column | Type | Null | Default | Constraint | Notes |
|---|---|---|---|---|---|

## 4. Access patterns → indexes
| # | Query (shape) | Frequency (QPS) | Index | Verified with EXPLAIN? |
|---|---|---|---|---|

## 5. Invariants and constraints
Unique / check / exclusion / FK constraints and the business rule each enforces.

## 6. Concurrency
Optimistic (`version`) vs pessimistic locking per operation; isolation level; idempotency tables.

## 7. Volume and growth
| Table | Rows now | Rows/day | Row size | Size in 1y / 3y | Retention / archival |
|---|---|---|---|---|---|

## 8. Partitioning / sharding plan
Key, strategy, trigger to apply, hot-spot analysis.

## 9. Replication, backup and recovery
HA setup, PITR window, restore test cadence, RPO/RTO.

## 10. Migration strategy
Tool (Flyway), expand/contract steps, backfill batching, lock timeouts, rollback note.

## 11. Data protection
PII columns, encryption, masking in non-prod, deletion (GDPR) procedure.
