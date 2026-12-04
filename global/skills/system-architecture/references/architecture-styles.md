# Architecture styles and boundaries

## Decision guide: how many deployable units?

| Style | Choose when | Costs |
|---|---|---|
| **Monolith** | Small team, unclear domain, MVP, < ~1k peak RPS | Coupling grows unless modules are enforced |
| **Modular monolith** (default) | Clear-ish domains, 1–5 teams, need fast iteration with clean seams | Discipline: module APIs, no cross-module table access (enforce with ArchUnit / Spring Modulith) |
| **Monolith + async workers** | Spiky background work (media processing, notifications, reports) | Queue operations, idempotent consumers |
| **Microservices** | Independent scaling profiles proven by data, independent deploy cadence needed by multiple teams, fault isolation requirement, different tech per domain | Network failures, distributed data, observability, platform team, contract testing, ~3–10× operational overhead |
| **Serverless/functions** | Bursty, low steady load, event glue | Cold starts, vendor limits, local testing, cost at high steady load |

Extraction triggers (write these as measurable statements): "module X needs 10× the instances of the
rest", "team Y blocked on release train > 2×/month", "module Z's failure must not affect checkout".
Extract along bounded-context seams, data first (own the tables), then the process.

## Domain-driven design essentials
- **Strategic:** subdomains (core / supporting / generic), bounded contexts, ubiquitous language,
  context map (partnership, customer–supplier, conformist, anti-corruption layer, open host service,
  published language).
- **Tactical:** aggregates enforce invariants in one transaction; reference other aggregates by ID;
  keep aggregates small; domain events record facts; repositories per aggregate root; value objects
  for money, quantities, identifiers.
- Rule of thumb: one transaction modifies one aggregate; cross-aggregate consistency is eventual via
  domain events (or a process manager/saga).

## Event-driven architecture
- **Event notification** (thin event, consumers call back) vs **event-carried state transfer** (fat
  event, consumers keep a local copy) vs **event sourcing** (events are the source of truth — use only
  with a strong audit/temporal requirement; it complicates schema evolution and queries).
- Requirements for any async flow: idempotent consumers, at-least-once delivery assumed, ordering scope
  stated (per key/partition), poison message → DLQ with alerting, schema versioning (backward
  compatible; registry for Avro/Protobuf), replay strategy, consumer lag monitoring.
- Choose a broker by need: PostgreSQL-backed queue / outbox poller (low volume, simplest), SQS/RabbitMQ
  (work queues, per-message ack), Kafka (high-throughput ordered logs, replay, stream processing,
  many consumers). Kafka is justified by throughput/retention/replay needs, not by "event-driven".
- Workflow engines (Camunda, Temporal, Step Functions) for long-running, human-in-the-loop or
  compensating business processes with visibility requirements.

## API architecture
| Style | Use for |
|---|---|
| REST/JSON (OpenAPI) | Public & web/mobile APIs, resource CRUD, cacheability |
| gRPC (Protobuf) | Internal service-to-service, streaming, strict contracts, low latency |
| GraphQL | Many client shapes over many entities; needs query cost limits & persisted queries |
| WebSocket / SSE | Server push, chat, live updates (SSE when one-directional) |
| Webhooks | Notify external systems; sign payloads, retry with backoff, idempotency keys |

API rules: version strategy, pagination (cursor for large/real-time sets), idempotency keys for
unsafe retried operations, consistent error model (RFC 9457 problem details), rate limits, timeouts,
backwards-compatible evolution (additive changes only within a version).

## Clean / hexagonal structure (per module)
`api` (controllers, DTOs) → `application` (use cases, transactions) → `domain` (entities, invariants,
domain services, ports) ← `infrastructure` (adapters: DB, messaging, HTTP clients). Dependencies point
inward. Domain has no framework imports where practical.

## Sources
- Martin Fowler: MonolithFirst, Microservice Premium, Strangler Fig — https://martinfowler.com/
- C4 model — https://c4model.com/
- Spring Modulith — https://docs.spring.io/spring-modulith/reference/
