---
name: performance-engineering
description: Measure and improve performance and capacity — QPS, throughput, concurrent users, p50/p95/p99 latency, storage and bandwidth estimation, load/stress/spike/soak testing with Grafana k6, database and cache bottlenecks, CPU/memory profiling, horizontal scaling and capacity planning. Use when setting performance targets, writing load tests, investigating slowness, sizing infrastructure, or validating that a system meets its NFRs.
argument-hint: "[system, endpoint or performance question]"
---

# Performance Engineering

Performance claims require measurements. Estimates guide design; load tests validate it; production
telemetry is the final judge. Never state "handles X RPS" without a test result showing it, including
the environment it ran on.

## Workflow
1. **Targets from NFRs.** For each critical operation: peak RPS, concurrency, p95/p99 latency, error
   rate, and the data volume it runs against. Use percentiles, never averages, for latency SLOs.
2. **Estimate** with `python3 ~/.claude/skills/system-architecture/scripts/capacity.py` (shows
   arithmetic). Use Little's law for pool sizing: `in_flight = RPS × latency`.
3. **Baseline profile.** Before optimising, measure: single-request latency breakdown (traces), DB
   query times (`pg_stat_statements`), CPU/memory/GC, connection pool wait time.
4. **Test plan** (`docs/templates/performance-test-plan.md`): scenarios, workload model (open model
   with arrival rate for web traffic), data volume, environment parity, pass/fail thresholds.
5. **Run tests** with k6 (`references/k6.md`):
   | Type | Shape | Finds |
   |---|---|---|
   | Smoke | 1–5 VUs, 1 min | Script and env correct |
   | Load | Ramp to expected peak, hold 15–30 min | Meets SLO at target |
   | Stress | Step beyond peak until failure | Breaking point, failure mode |
   | Spike | Sudden 5–10× burst | Autoscaling, queueing, recovery |
   | Soak | Normal load for hours | Leaks, pool exhaustion, GC drift, disk growth |
   | Breakpoint | Ramp arrival rate until thresholds fail | Max sustainable throughput |
6. **Analyse** bottleneck with USE (utilisation, saturation, errors) for resources and RED (rate,
   errors, duration) for services. Find the first saturated resource: CPU, DB connections, locks, I/O,
   network, thread pool, GC, downstream limit.
7. **Fix one thing at a time**, re-run the same test, compare. Record before/after numbers.
8. **Capacity plan:** headroom (target ≤ 60–70% utilisation at peak), scaling unit (RPS per instance
   measured), scaling triggers, cost per 1k RPS.

## Common bottlenecks and remedies
| Symptom | Likely cause | Remedy |
|---|---|---|
| p99 ≫ p50 | Lock contention, GC pauses, pool waits, slow dependency | Traces; pool metrics; GC logs; bulkheads |
| Throughput plateaus, CPU low | Connection pool/thread limits, locks, downstream limit | Raise only after checking DB capacity; async I/O |
| DB CPU high | Missing index, N+1, sequential scans | `EXPLAIN ANALYZE`; index; batch; cache |
| Latency rises over hours | Memory leak, unbounded cache/queue, table bloat | Soak test + heap dump; bounds; vacuum |
| Errors at spike | Cold autoscaling, no queueing/shedding | Pre-warm, min capacity, rate limit, queue |
| Cache doesn't help | Low hit ratio, wrong key, stampede | Measure hit ratio; coalescing; TTL jitter |

## Rules
- Test against production-like data volumes; an empty DB lies.
- Don't load test shared/production environments without explicit approval.
- Load generator must not be the bottleneck (check its CPU).
- Report environment (instance sizes, versions, data volume) with every result.

## Deliverables
Performance test plan, k6 scripts under `perf/`, results summary with p50/p95/p99, throughput, error
rate, resource utilisation, bottleneck analysis and capacity plan.

## Quality checklist
- [ ] Targets expressed as percentiles + throughput + error rate.
- [ ] k6 thresholds encode the SLO so the run fails automatically when missed.
- [ ] Workload model reflects real mix (read/write ratio, think time or arrival rate).
- [ ] Bottleneck identified with evidence (metric/trace), not intuition.
- [ ] Before/after numbers for every optimisation.
- [ ] Results labelled with environment; NOT VERIFIED if k6/env unavailable.

## References
- `references/k6.md` — script templates and threshold patterns.
