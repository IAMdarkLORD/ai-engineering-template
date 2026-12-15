# Cache stampede mitigation

- **validationStatus:** VERIFIED
- **tags:** cache, redis, performance, hot-key

## Problem
Popular keys expire simultaneously; thousands of requests miss cache and hammer the origin.

## Failure scenario
Flash sale product page TTL expires; DB CPU hits 100% and errors cascade.

## Root cause
Synchronized expiry without request coalescing.

## Recommended solution
Single-flight (mutex per key), jitter on TTL, optional early probabilistic refresh before expiry.

## Implementation guidance
- `SET key value NX EX ttl` as lock for recomputation.
- Stagger TTL by `base + random(0, jitter)`.
- Monitor `cache_miss_storm` via miss rate / origin QPS ratio.

## Trade-offs
Slightly stale values during early refresh; lock contention on extremely hot keys.

## When not to use
Low-traffic keys where simplicity beats coordination.

## Verification scenarios
Expire a hot key under load — origin QPS stays near single-digit multiples of recompute cost, not client count.

## References
- AWS / Redis best practices on hot keys and TTL jitter

## Confidence
High.