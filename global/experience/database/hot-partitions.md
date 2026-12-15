# Hot partitions and hot keys

- **validationStatus:** VERIFIED
- **evidenceClass:** threshold_requires_validation
- **tags:** database, sharding, feed, celebrity

## Problem
Sharding by `user_id` still creates hotspots when one key dominates traffic (celebrity, global counter).

## Failure scenario
All writes for trending hashtag land on one shard; replication lag breaks read-your-writes.

## Root cause
Poor shard key selection for skewed access patterns.

## Recommended solution
Salting hot keys, sub-sharding counters, or moving hot entities to dedicated resources with aggressive caching.

## Implementation guidance
- Detect skew via per-shard QPS metrics.
- For counters use per-shard partial aggregates merged at read time.

## Trade-offs
Read complexity vs write scalability.

## When not to use
Uniformly distributed tenants with proven low skew.

## Verification scenarios
Synthetic 80/20 access — no single shard exceeds 2× mean QPS after mitigation.

## References
- DynamoDB / Cassandra hot partition guidance

## Confidence
Medium-high; exact split strategy is workload-specific.