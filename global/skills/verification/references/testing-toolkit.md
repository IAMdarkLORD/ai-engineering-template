# Testing toolkit recipes

## Testcontainers + Spring Boot (Boot 3.1+)
```java
@SpringBootTest
@Testcontainers
class BookingConcurrencyIT {
  @Container @ServiceConnection
  static PostgreSQLContainer<?> pg = new PostgreSQLContainer<>("postgres:16-alpine");

  @Autowired BookingService service;

  @Test
  void onlyOneBuyerGetsTheLastSeat() throws Exception {
    var seatId = fixtures.seatWithCapacity(1);
    int buyers = 50;
    var start = new CountDownLatch(1);
    try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
      var results = IntStream.range(0, buyers)
          .mapToObj(i -> pool.submit(() -> { start.await(); return service.tryBook(seatId, "u" + i); }))
          .toList();
      start.countDown();
      long winners = results.stream().filter(f -> get(f).isSuccess()).count();
      assertThat(winners).isEqualTo(1);
    }
  }
}
```
Requires a Docker-compatible runtime. If Docker is unavailable, report integration tests as NOT VERIFIED.
Docs: https://java.testcontainers.org/

## Property-based testing
- Java: jqwik `@Property void totalNeverNegative(@ForAll List<@Positive Long> amounts)`.
- TS: fast-check `fc.assert(fc.property(fc.array(fc.integer()), xs => sort(sort(xs)) equals sort(xs)))`.
- Python: Hypothesis `@given(st.lists(st.integers()))`.
Good properties: round-trip (encode/decode), idempotence, invariants (balance ≥ 0), commutativity,
oracle equivalence (differential).

## Differential testing
Run old and new implementations on the same inputs (recorded production-like samples or generated) and
compare outputs; log and triage every diff. Useful for rewrites, query optimisations, migrations.

## Contract testing
- Consumer-driven (Pact): consumer publishes expectations; provider verifies in CI.
- Spring Cloud Contract: provider-owned contracts generate stubs + tests.
- Events: schema registry compatibility checks (backward) in CI.

## Playwright
- `npx playwright test --project=chromium`; traces on first retry; `--reporter=list` for evidence.
- Use route mocking for third-party failures; seeded test data through APIs, not UI clicks.
Docs: https://playwright.dev/docs/best-practices

## Mutation testing
- Java: PIT (`pitest-maven`), TS: Stryker. Run on domain packages; review surviving mutants.

## Flakiness checklist
Shared state between tests · time/zone dependence · ordering assumptions · async without awaits ·
port conflicts · reliance on external network · insufficient container readiness waits.
