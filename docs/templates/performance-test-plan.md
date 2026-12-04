# Performance Test Plan: <System / release>

## 1. Objectives and SLO targets
| Operation | Peak RPS | p95 | p99 | Error rate | Source (NFR) |
|---|---|---|---|---|---|

## 2. Workload model
Traffic mix (% per endpoint), arrival model (open, arrival-rate), think time, user data distribution
(hot keys / celebrities), payload sizes.

## 3. Scenarios
| Type | Shape | Duration | Pass criteria (k6 thresholds) |
|---|---|---|---|
| Smoke | 5 VUs | 1 min | 0 errors |
| Load | ramp to peak, hold | 30 min | SLOs met |
| Stress | step to 2–3× peak | until break | graceful degradation, recovery |
| Spike | 10× in 10 s | 5 min | no cascading failure; recovers < 2 min |
| Soak | normal load | 4 h | no drift in latency/memory |

## 4. Environment
Instance types/counts, DB size and data volume (production-like), versions, generator location and capacity.

## 5. Monitoring during tests
Dashboards: RED per endpoint, DB (CPU, connections, locks, slow queries), JVM/GC, pools, cache hit ratio, queue lag.

## 6. Results (fill after each run)
| Run | Date | Commit | Scenario | Throughput | p50 | p95 | p99 | Errors | Bottleneck | Result |
|---|---|---|---|---|---|---|---|---|---|---|

## 7. Findings and actions
