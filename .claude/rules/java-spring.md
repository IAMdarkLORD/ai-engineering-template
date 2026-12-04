---
paths:
  - "**/*.java"
  - "**/pom.xml"
  - "**/build.gradle*"
  - "**/application*.yml"
  - "**/application*.properties"
---
# Java / Spring Boot rules

- Follow `/backend-engineering`. Module layout: `api` → `application` → `domain` ← `infrastructure`.
- Constructor injection; immutable DTOs (`record`); no entity exposure in APIs.
- `@Transactional` on application services only; no remote calls inside transactions (use outbox).
- `spring.jpa.open-in-view=false`; Flyway for schema; `ddl-auto` must be `validate` or `none`.
- Every outbound client has connect/read timeouts; retries only for idempotent calls.
- Tests: JUnit 5 + AssertJ; Testcontainers (`@ServiceConnection`) for DB/Kafka/Redis — no H2 for
  PostgreSQL-specific behaviour. Name tests after behaviour.
- Money: `BigDecimal`/minor units, never `double`. Time: `Instant`/`OffsetDateTime` + injected `Clock`.
- Run `scripts/verify.sh fast` (Maven `test`) after changes; `full` (`verify`) before done.
