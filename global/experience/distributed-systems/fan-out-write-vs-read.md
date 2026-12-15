# Fan-out on write vs fan-out on read

- **validationStatus:** VERIFIED
- **evidenceClass:** context_dependent (follower-count thresholds are not universal constants)
- **tags:** feed, social, scaling, celebrity

## Problem
Delivering a home timeline when users have vastly different follower counts.

## Failure scenario
A celebrity posts; fan-out-on-write inserts millions of rows and saturates write IOPS, delaying all users.

## Root cause
Treating all accounts as homogeneous in write amplification.

## Recommended solution
Hybrid: fan-out-on-write for normal users (bounded follower cap), fan-out-on-read or dedicated shards for celebrities; merge at read time with caching.

## Implementation guidance
- Threshold follower count (e.g. 10k) switches strategy per author.
- Precompute in async workers with backpressure; never synchronous full fan-out in the post API.
- Cache hot celebrity post lists separately from per-user timelines.

## Trade-offs
Read path complexity and eventual consistency vs bounded write load.

## When not to use
Small closed groups where full materialization fits in memory.

## Verification scenarios
Load test post from 1M-follower account — p95 post API latency stays within NFR while fan-out completes asynchronously.

## Evidence classification
- **Pattern:** hybrid fan-out is widely documented for social timelines.
- **Thresholds:** any numeric follower cap (e.g. 10k) must be validated against product traffic — do not treat as universally verified.

## References
- [Twitter timeline scaling (High Scalability, historical)](https://highscalability.com/blog/2013/7/16/the-architecture-twitter-uses-to-deal-with-150m-active-users.html)
- `/system-architecture` capacity worksheet for write QPS

## Confidence
High as a pattern; thresholds must be validated with product-specific traffic.