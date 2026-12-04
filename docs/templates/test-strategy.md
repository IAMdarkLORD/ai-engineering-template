# Test Strategy: <System>

## 1. Quality goals and risks
Top risks (e.g. double booking, payment duplication, data leak) and how testing addresses each.

## 2. Test levels
| Level | Scope | Tools | Runs where | Gate |
|---|---|---|---|---|
| Unit | domain logic | JUnit 5/AssertJ · Vitest · pytest | local + CI | `verify.sh fast` |
| Property-based | invariants | jqwik · fast-check · Hypothesis | CI | |
| Integration | DB, broker, cache | Testcontainers | CI | `verify.sh full` |
| Contract | API/event compatibility | Pact / Spring Cloud Contract | CI | |
| E2E journeys | critical user journeys | Playwright | CI (staging) | pre-release |
| Performance | SLO validation | k6 | perf env | pre-release |
| Security | SAST, deps, secrets, DAST | CI scanners | CI | release |

## 3. Traceability
| Acceptance criterion | Test(s) |
|---|---|

## 4. Test data
Synthetic generators, no production data; masking rules if any.

## 5. Environments and dependencies
Docker/Testcontainers requirement, external service simulation (WireMock), seeded data.

## 6. Flakiness policy
Flaky = bug; quarantine only with an issue and owner; tracked weekly.

## 7. Coverage and limitations
What isn't tested and why; mutation testing targets for critical modules.

## 8. Evidence
Where results live (`.verification/`, CI artifacts); what goes into PR descriptions.
