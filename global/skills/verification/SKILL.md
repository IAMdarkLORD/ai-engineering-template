---
name: verification
description: Test strategy and evidence-based verification — TDD, unit, integration (Testcontainers), contract, end-to-end (Playwright), regression, property-based and differential testing, coverage limits and independent verification. Use when writing tests, deciding what to test, before claiming a feature works, before commits/PRs, or when asked to verify, prove or validate behaviour.
argument-hint: "[feature, change or test scope]"
---

# Verification and Testing

**Rule zero:** code that was generated is not code that works. A claim of "works", "fixed", "passes"
requires a command you ran in this session and its output. Missing tooling = `NOT VERIFIED`, never PASS.

## Test pyramid by purpose
| Level | Proves | Tools (Java / TS / Python) | Speed |
|---|---|---|---|
| Unit | Domain logic, invariants, edge cases | JUnit 5 + AssertJ / Vitest / pytest | ms |
| Property-based | Invariants hold for generated inputs | jqwik / fast-check / Hypothesis | s |
| Integration | SQL, transactions, serialization, broker wiring against real deps | Testcontainers (PostgreSQL, Kafka, Redis) | s |
| Contract | Provider and consumer agree on API/event shape | Spring Cloud Contract / Pact | s |
| E2E / journey | Critical user journeys through the real stack | Playwright | s–min |
| Regression | A fixed bug stays fixed | Test named after the bug/issue | — |
| Differential | New impl ≡ reference impl (rewrite, optimisation, migration) | Same inputs → compare outputs | — |
| Performance | Latency/throughput targets | k6 (`/performance-engineering`) | min |

## TDD loop (for new behaviour and bug fixes)
1. Write the smallest failing test that expresses the requirement/acceptance criterion. **Run it and
   see it fail for the right reason** (paste the failure).
2. Implement the minimum to pass. Run → green (paste result).
3. Refactor with tests green. Commit-sized increments.
For a bug: reproduce with a failing test first; the test is the proof of the fix.

## What to test (prioritise by risk)
- Every acceptance criterion (Given/When/Then → test name).
- Invariants and state transitions (illegal transitions rejected).
- Boundaries: empty, one, many, max, max+1, unicode, time zones/DST, null/missing fields.
- Concurrency: two actors on the same resource (double booking, double submit, lost update) — use
  real DB + parallel threads/`CountDownLatch`, assert exactly one winner.
- Failure paths: dependency timeout/5xx, retries are idempotent, partial failure compensates.
- Security: unauthenticated, wrong tenant/owner (BOLA), invalid input rejected.

## Rules
- Never weaken, skip, `@Disabled`, or delete a failing test to make a build pass without explicit
  approval. Never change expected values to match buggy output.
- No mocks of the thing under test; mock only at process boundaries you don't own (use WireMock /
  Playwright route mocks). Prefer real PostgreSQL via Testcontainers over H2.
- Tests must be deterministic: control time (`Clock`), randomness (seeded), and ordering; no sleeps —
  await conditions (Awaitility / Playwright auto-wait).
- Coverage is a smell detector, not a goal. High line coverage with weak assertions proves little;
  consider mutation testing (PIT / Stryker) for critical domain code.
- Flaky test = bug. Quarantine with an issue link only with approval; never retry-until-green silently.

## Evidence protocol
1. Run the project's verification entry point if present: `scripts/verify.sh fast` (format, lint, unit)
   during development, `scripts/verify.sh full` (build + all tests) before declaring done.
   It writes logs to `.verification/` — cite the log path.
2. Otherwise run the stack's commands directly (`./mvnw -B verify`, `npm test`, `pytest -q`).
3. Report in this shape:
```
VERIFICATION
- Command: ./mvnw -B -q verify           Result: PASS (exit 0), 142 tests, 0 failures
- Command: npx playwright test checkout   Result: FAIL (exit 1) — 1 failed: "retry on 503"
- NOT VERIFIED: load test (k6 not installed)
```
4. For substantial work, delegate to the `verification-agent` for an independent run.

## Deliverables
Tests at the right levels, a test strategy for new systems (`docs/templates/test-strategy.md`), and a
verification report with commands, exit codes and log paths.

## Quality checklist
- [ ] Each acceptance criterion maps to ≥1 automated test.
- [ ] Failing test observed before the fix (for bugs and new behaviour).
- [ ] Integration tests use real dependencies (Testcontainers) for SQL/broker behaviour.
- [ ] Concurrency and failure paths tested where the domain has them.
- [ ] No disabled/weakened tests introduced.
- [ ] Evidence (commands + exit codes + counts) reported; gaps listed as NOT VERIFIED.

## References
- `references/testing-toolkit.md` — Testcontainers, Playwright, property-based and contract recipes.
