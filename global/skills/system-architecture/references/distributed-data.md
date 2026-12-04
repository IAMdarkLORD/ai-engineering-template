# Distributed data: consistency, replication, partitioning, caching, messaging, transactions

## Consistency — choose per operation, not per system
| Model | Meaning | Typical use |
|---|---|---|
| Strong / linearizable | Reads see the latest committed write | Money, inventory, seat booking, uniqueness |
| Read-your-writes | A user sees their own writes | Profile edits, posting content |
| Monotonic reads | No going back in time | Feeds, timelines (sticky sessions or version tokens) |
| Causal | Effects after causes | Comments after posts, chat ordering per conversation |
| Eventual | Converges eventually | Counters, search indexes, analytics, recommendations |

CAP: under a partition choose availability or consistency. PACELC: else choose latency or consistency.
State the choice for each critical operation in the HLD.

## Replication
- Single-leader (PostgreSQL streaming replication): simple; replicas lag → route read-your-writes
  reads to primary or use LSN/version tokens. Synchronous replica to reduce RPO at a latency cost.
- Multi-leader: multi-region writes; conflict resolution required (LWW loses data — prefer CRDTs or
  domain merge rules). Avoid unless needed.
- Leaderless/quorum (Cassandra/Dynamo style): `R + W > N` for read-after-write per key; tunable.

## Partitioning / sharding
- Choose the key from the dominant access pattern; check skew (celebrity users, hot products, time).
- Hash partitioning spreads load but kills range scans; range partitioning keeps ranges but hot-spots
  on monotonic keys. PostgreSQL declarative partitioning (by time) handles retention cheaply.
- Before sharding: indexes → query fixes → vertical scaling → read replicas → caching → partitioning
  tables → archival → then sharding (Citus, app-level, or a distributed SQL DB). Resharding plan required.
- Hot-key mitigations: key salting, request coalescing, local caches, write batching, fan-out on read
  for celebrities.

## Caching
| Pattern | Notes |
|---|---|
| Cache-aside | Default. App reads cache, falls back to DB, populates with TTL. Invalidate on write. |
| Read-through / write-through | Cache library owns loading/writing; simpler code, tighter coupling |
| Write-behind | Fast writes, risk of loss — rarely appropriate for business data |
| CDN / HTTP caching | Static and public content; `Cache-Control`, `ETag`, signed URLs |

Risks and mitigations: stampede (request coalescing, early probabilistic refresh, locks), stale data
(TTL + event invalidation; version keys), cold start (warm-up), memory bound (eviction policy;
working-set estimate), cache as source of truth (never for money). Measure hit ratio; a cache under
~80% hit ratio for a hot path is a design smell.

## Messaging and queues
- Delivery is at-least-once in practice → consumers must be idempotent (dedupe table keyed by
  message ID, or natural idempotency via upserts/conditional writes).
- Ordering only within a partition/key. Choose the key = entity whose order matters.
- Backpressure: bounded queues, consumer concurrency limits, lag alerts, autoscaling on lag.
- Retries: exponential backoff + jitter, max attempts, then DLQ + alert + replay tool.

## Distributed transactions
- Avoid 2PC across services. Options:
  - **Transactional outbox:** write business row + outbox row in one local transaction; relay
    publishes (poller or CDC/Debezium). Guarantees no lost events; consumers dedupe.
  - **Saga:** sequence of local transactions with compensations. Orchestrated (Camunda/Temporal/
    state machine — visibility, central logic) vs choreographed (events — loose coupling, harder to
    trace). Model compensation for every step and the "can't compensate" cases (emails sent).
  - **Reservation/TCC pattern:** reserve (hold with expiry) → confirm/cancel; good for seats/inventory.
- Idempotency keys on every externally retried command (payments!).

## Concurrency control in a single database
- Optimistic locking (`version` column, `@Version`) for low-contention updates.
- Pessimistic `SELECT … FOR UPDATE` for short high-contention critical sections; `SKIP LOCKED` for
  job queues and seat allocation; `NOWAIT` to fail fast.
- Unique constraints and exclusion constraints are the strongest invariant guards — prefer them to
  application checks ("check then insert" races).
- Isolation: PostgreSQL default READ COMMITTED; SERIALIZABLE gives safety with retry-on-40001.

## Sources
- PostgreSQL docs: MVCC, explicit locking, partitioning — https://www.postgresql.org/docs/current/
- Kafka design docs — https://kafka.apache.org/documentation/#design
- Fowler: patterns of distributed systems — https://martinfowler.com/articles/patterns-of-distributed-systems/
- microservices.io: saga, transactional outbox — https://microservices.io/patterns/
