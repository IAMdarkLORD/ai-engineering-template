# Spring Boot reference notes

Verify against the Spring Boot version in the build file — https://docs.spring.io/spring-boot/

## Internals worth knowing
- **Auto-configuration:** `@ConditionalOnClass/OnMissingBean/OnProperty`; debug with `--debug` or
  `/actuator/conditions`. Override by declaring your own bean, not by excluding blindly.
- **Proxies:** `@Transactional`, `@Cacheable`, `@Async` work via proxies → self-invocation bypasses
  them; final/private methods are not advised.
- **Transaction propagation:** `REQUIRED` default; `REQUIRES_NEW` suspends the outer tx (uses a second
  connection — pool sizing!); rollback only on unchecked exceptions by default.
- **Open Session in View** is on by default (`spring.jpa.open-in-view`) — disable it to avoid lazy
  loading in controllers and long-held connections.
- **Connection pool (HikariCP):** pool size ≈ what the DB can handle concurrently (start ~10–20 per
  instance; total across instances < DB `max_connections` minus headroom). Set
  `connection-timeout`, `max-lifetime` < DB/network idle timeouts.
- **Virtual threads:** `spring.threads.virtual.enabled=true` (Boot 3.2+, Java 21). Bound concurrency to
  downstreams with semaphores/bulkheads — virtual threads remove the thread-pool safety valve.
- **Graceful shutdown:** `server.shutdown=graceful`, plus readiness probe flip
  (`management.endpoint.health.probes.enabled=true`).

## Project layout (modular monolith)
```
com.acme.shop
├── catalog/        (module: api/, application/, domain/, infrastructure/)
├── ordering/
├── payments/
└── shared/         (only truly shared kernel: Money, ids, errors)
```
Enforce module boundaries with Spring Modulith (`ApplicationModules.of(App.class).verify()`) or ArchUnit.

## Testing
- `@SpringBootTest` sparingly; prefer slices: `@WebMvcTest`, `@DataJpaTest`, `@JsonTest`.
- Testcontainers with `@ServiceConnection` (Boot 3.1+) for PostgreSQL/Kafka/Redis; reuse containers
  across tests for speed; never H2 as a stand-in for PostgreSQL-specific SQL.
- MockMvc / `RestTestClient`/`WebTestClient` for HTTP; WireMock for third-party APIs.
- Spring Cloud Contract or Pact for consumer-driven contracts between services.

## Security
- `spring-boot-starter-oauth2-resource-server` with issuer URI; validate `aud`.
- Method security (`@PreAuthorize`) for coarse checks + explicit ownership checks in services.
- Actuator: expose only `health,info,prometheus` publicly-internal; protect the rest.
- CSRF required for cookie-session browser apps; stateless bearer-token APIs typically disable it.

## Observability
- `micrometer-registry-prometheus`; `micrometer-tracing-bridge-otel` + OTLP exporter, or the OTel Java
  agent. Add `traceId` to the logging pattern. Use `@Observed` or `ObservationRegistry` for custom spans.

## Common pitfalls
- `@Transactional` on private methods (ignored); catching exceptions inside tx then expecting rollback.
- Lazy loading outside tx → `LazyInitializationException` (or N+1 with OSIV on).
- `CascadeType.ALL`/`REMOVE` on many-to-many.
- Using `ddl-auto=update` outside throwaway prototypes — use Flyway/Liquibase.
- Jackson serialising entities directly (lazy proxies, data leaks) — use DTOs.
