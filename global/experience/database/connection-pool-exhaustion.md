# Connection pool exhaustion

- **validationStatus:** VERIFIED
- **tags:** database, postgres, reliability, performance

## Problem
Application threads block waiting for DB connections; latency spikes and timeouts propagate.

## Failure scenario
Traffic doubles; each request opens nested parallel queries; pool size 20 is exhausted in seconds.

## Root cause
Unbounded async fan-out and missing timeouts on DB calls.

## Recommended solution
Right-size pool (`connections ≈ ((core_count*2) + spindle_count)` as starting heuristic), enforce statement timeouts, limit concurrent DB work per request.

## Implementation guidance
- Separate pools for batch vs online if needed.
- Reject overload early (503) when pool wait exceeds threshold.
- Alert on `pool_waiting_threads` and p95 acquire time.

## Trade-offs
Lower peak throughput unless you scale instances or read replicas.

## When not to use
N/A — pools are always finite.

## Verification scenarios
Soak test with slow query injection — system degrades gracefully without deadlock.

## References
- HikariCP pool sizing wiki
- PostgreSQL `statement_timeout`

## Confidence
High.