# Data stores and messaging — practical rules

## PostgreSQL (default system of record)
- Types: `uuid` (v7 for index locality where available) or `bigint identity`; `timestamptz`;
  money as `bigint` minor units or `numeric(19,4)` — never float; `text` + check constraints over
  varchar(n); `jsonb` for genuinely schemaless attributes only.
- Constraints encode invariants: `NOT NULL`, `UNIQUE`, `CHECK`, FKs, exclusion constraints
  (no overlapping bookings).
- Indexes: one per proven access pattern; composite order = equality columns then range/sort;
  partial indexes for hot subsets; `INCLUDE` for index-only scans; `CREATE INDEX CONCURRENTLY` on
  large live tables (cannot run inside a transaction — Flyway needs a non-transactional migration).
- Migrations: expand → backfill (batched) → switch reads/writes → contract. Adding a NOT NULL column
  with a volatile default, changing column types, or adding FKs without `NOT VALID` can lock large
  tables. Set `lock_timeout` in migrations.
- Diagnose: `EXPLAIN (ANALYZE, BUFFERS)`, `pg_stat_statements`, `pg_stat_activity`, autovacuum stats,
  bloat. Keep transactions short to avoid blocking vacuum.
- Scale path: query/index fixes → bigger instance → read replicas → partitioning → archival → sharding.

## MongoDB (when the document model fits)
- Model around access patterns; embed what is read together and bounded in size; reference unbounded
  relations. 16 MB document limit.
- Indexes follow ESR (Equality, Sort, Range). Check with `explain("executionStats")`.
- Use `writeConcern: majority` and `readConcern: majority` for important data; multi-document
  transactions exist but cost — design to avoid them.
- Shard key: high cardinality, even distribution, matches main query; hard to change later.

## Redis
- Use for: cache, rate limiting, ephemeral sessions, leaderboards (sorted sets), short-lived locks with
  care, pub/sub for non-durable fan-out. Not a durable system of record by default.
- Every key has a TTL unless deliberately permanent; namespaced keys (`svc:entity:id:v2`).
- Avoid big keys and `KEYS *`; use `SCAN`. Watch memory and eviction policy (`allkeys-lru` for cache).
- Distributed locks (Redlock) are not safe for correctness under all failures — use fencing tokens or
  DB constraints for correctness; Redis locks only for efficiency.

## Kafka
- Topic design: key = entity whose ordering matters; partitions sized for target consumer parallelism
  and throughput (plan with ~10 MB/s per partition conservatively); retention matched to replay needs.
- Producer: `acks=all`, idempotence enabled (default in recent clients), sensible `linger.ms`/batching.
- Consumer: manual commit after processing; idempotent handling; bounded retries → retry topic → DLT.
- Exactly-once semantics apply within Kafka read-process-write; side effects to external systems still
  need idempotency.
- Schemas: Avro/Protobuf/JSON Schema with registry and backward compatibility; never break consumers.
- Monitor: consumer lag, under-replicated partitions, request latency, rebalances.

## Choosing between them (summary)
| Need | Default |
|---|---|
| Relational integrity, transactions, ad-hoc queries | PostgreSQL |
| Flexible documents with bounded aggregates | MongoDB (or PostgreSQL `jsonb` first) |
| Sub-ms reads of hot data | Redis (after measuring DB + indexes is insufficient) |
| High-throughput event log, replay, many consumers | Kafka |
| Simple background jobs | DB-backed queue / SQS |
| Full-text search | PostgreSQL FTS first; OpenSearch when relevance/scale demands it |
| Long-running business processes | Camunda/Temporal |

Sources: https://www.postgresql.org/docs/current/ · https://www.mongodb.com/docs/ ·
https://redis.io/docs/ · https://kafka.apache.org/documentation/
