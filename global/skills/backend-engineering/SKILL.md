---
name: backend-engineering
description: Implement and review backend services with Java 21+/Spring Boot as the default profile — clean/hexagonal architecture, DDD, SOLID, REST/gRPC APIs, API security, PostgreSQL/MongoDB/Redis/Kafka integration, transactions, idempotency, concurrency, caching, observability and performance. Also adapts to Node/TypeScript, Python, Go or Kotlin when the project uses them. Use when writing or reviewing backend code, designing APIs or persistence, or fixing backend bugs.
argument-hint: "[feature, endpoint or module]"
---

# Backend Engineering

Default profile: **Java 21+ (LTS), Spring Boot 3.x, Maven, PostgreSQL, Flyway, JUnit 5, AssertJ,
Testcontainers, Micrometer + OpenTelemetry.** Detect the project's actual stack first (`pom.xml`,
`build.gradle*`, `package.json`, `pyproject.toml`, `go.mod`) and follow its existing conventions over
these defaults. Check the versions in the build file before using version-specific APIs.

## Workflow for a backend change
1. **Locate the boundary.** Which module/bounded context owns this? Read its existing API, domain
   model, tests and migrations before writing code.
2. **Define the contract first.** Endpoint/command/event shape, validation rules, error cases (RFC 9457
   problem details), idempotency semantics, authz rule. Update OpenAPI/proto if the project has one.
3. **Write a failing test** at the right level (`/verification`): domain unit test for invariants;
   slice/integration test (`@WebMvcTest`, `@DataJpaTest` + Testcontainers) for wiring and SQL.
4. **Implement inside-out:** domain → application service (transaction boundary) → adapters.
5. **Persistence:** migration file (never edit an applied migration), indexes for the new access
   pattern, constraints that encode invariants. Check query plans for hot paths (`EXPLAIN ANALYZE` on
   representative data in a local/test DB — never production).
6. **Cross-cutting:** authz check, input validation, structured logging (no PII/secrets), metrics,
   trace spans for external calls, timeouts on every client.
7. **Run checks** (`scripts/verify.sh fast`, then `full` before declaring done) and report evidence.

## Engineering rules
- **SOLID & clean architecture:** domain has no framework dependencies where practical; adapters
  implement ports; constructor injection only; no field injection; no static mutable state.
- **Transactions:** `@Transactional` on application services, not controllers or repositories;
  keep them short; never call remote services inside a DB transaction (use outbox); know that
  self-invocation bypasses the proxy; read-only transactions for queries.
- **Idempotency:** every retried unsafe operation (payments, orders, webhooks, consumers) has an
  idempotency key with a unique constraint and a stored response/outcome.
- **Concurrency:** prefer DB constraints and optimistic locking (`@Version`); `SELECT … FOR UPDATE
  SKIP LOCKED` for work queues; virtual threads (Java 21) for blocking I/O-heavy workloads, but watch
  pinning with `synchronized` around I/O and size DB pools by the DB, not the thread count.
- **Data access:** no N+1 (use fetch joins / entity graphs / projections); paginate everything with
  bounded page sizes; avoid `findAll()`; DTO projections for read models; batch writes.
- **Caching:** only with a measured or calculated need; define key, TTL, invalidation and stampede
  protection; never cache authorisation decisions without tenant/user in the key.
- **Messaging (Kafka/SQS/Rabbit):** idempotent consumers, explicit key for ordering, retry topics/DLQ,
  schema compatibility, consumer lag metrics; produce via outbox for consistency with DB writes.
- **APIs:** consistent resource naming, cursor pagination, `ETag`/conditional requests where useful,
  versioning policy, rate limits; gRPC deadlines always set.
- **Security:** OWASP ASVS L2 baseline — authn via OAuth2 resource server/JWT validation (issuer,
  audience, expiry), object-level authz on every lookup, parameterised queries only, validate input
  with Bean Validation, output encoding, CORS allow-list, secrets from environment/secret manager.
- **Errors:** never swallow exceptions; map domain errors to 4xx, unexpected to 5xx without leaking
  internals; log once at the boundary with a correlation/trace ID.
- **Observability:** Micrometer metrics (RED: rate, errors, duration) per endpoint and dependency;
  OTel tracing with context propagation across HTTP and messaging; structured JSON logs.

## Deliverables
Working code + tests + migration + updated API spec + evidence of checks; for non-trivial changes an
LLD note or ADR (`docs/templates/`).

## Quality checklist
- [ ] Contract defined (incl. errors, idempotency, authz) before implementation.
- [ ] Failing test written first where practical; tests pass locally with output shown.
- [ ] No remote calls inside DB transactions; timeouts on all clients.
- [ ] Migration is additive/backward-compatible (expand → migrate → contract) and reviewed.
- [ ] Indexes support new queries; no N+1; pagination bounded.
- [ ] AuthZ enforced at object level; inputs validated; no secrets/PII in logs.
- [ ] Metrics/traces for new external calls and endpoints.
- [ ] `database-reviewer` / `security-reviewer` used for schema or auth-sensitive changes.

## References
- `references/spring-boot.md` — Spring Boot specifics, internals and pitfalls.
- `references/data-and-messaging.md` — PostgreSQL, MongoDB, Redis, Kafka practices.
- `references/other-stacks.md` — Node/TypeScript, Python, Go equivalents.
