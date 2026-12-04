# Capacity estimation

Show inputs, formula, result and unit for every number. Round deliberately and say so. Estimates are
for sizing decisions (order of magnitude), not for promises — validate with load tests later.

## Core formulas
| Quantity | Formula |
|---|---|
| Average QPS | `requests_per_day / 86,400` |
| Peak QPS | `average_QPS × peak_factor` (typ. 2–5; event spikes 10–100) |
| Concurrency (Little's law) | `concurrent_requests = arrival_rate × latency_seconds` |
| Concurrent users | `DAU × avg_session_minutes / minutes_in_active_window` (or measured ratio) |
| Storage/day | `writes_per_day × avg_object_size` |
| Storage/year (raw) | `storage_per_day × 365` |
| Provisioned storage | `raw × replication_factor × (1 + index_overhead) × (1 + headroom)` |
| Bandwidth | `QPS × avg_payload_bytes × 8` → bits/s |
| Cache working set | `hot_fraction × object_count × avg_object_size` (80/20 rule as a first guess) |
| Servers (CPU-bound) | `peak_QPS / sustainable_QPS_per_instance × (1 + headroom)`, min 2 per AZ for HA |
| Availability budget | `(1 − SLO) × period` — 99.9% ≈ 43.8 min/month, 99.95% ≈ 21.9 min, 99.99% ≈ 4.4 min |
| Serial availability | `A_total = A1 × A2 × … ` (dependencies multiply down) |
| Parallel redundancy | `A = 1 − (1 − A_i)^n` (assumes independent failures — usually optimistic) |

## Reference numbers (order of magnitude; verify for your hardware/version)
| Item | Typical |
|---|---|
| Main memory reference | ~100 ns |
| SSD random read | ~16–100 µs |
| Same-AZ network round trip | ~0.5 ms; cross-AZ ~1–2 ms; cross-region 30–150 ms |
| Single PostgreSQL primary (well-indexed OLTP, simple queries) | thousands to low tens of thousands TPS; benchmark it |
| Redis single shard | ~100k simple ops/s |
| Kafka partition | ~10 MB/s write is a conservative planning number |
| Spring Boot instance (simple JSON CRUD, 2 vCPU) | ~1–5k RPS depending on work; measure with k6 |
| 1 million requests/day | ≈ 11.6 RPS average |
| 1 billion requests/day | ≈ 11.6k RPS average |

Seconds per day = 86,400 (≈ 10^5 for mental maths). Year ≈ 3.15 × 10^7 s.

## Calculator
`python3 ${CLAUDE_SKILL_DIR}/scripts/capacity.py --help`

Example:
```
python3 capacity.py --dau 10000000 --reads-per-user 50 --writes-per-user 2 \
  --peak-factor 3 --write-size-kb 2 --read-size-kb 10 --retention-years 5 \
  --replication 3 --latency-ms 120
```
The script prints each formula with its substitution so the output can be pasted into `capacity.md`.

## Worked example (photo-sharing feed, illustrative assumptions)
- 10M DAU, 50 feed reads/user/day, 2 posts/user/day, peak factor 3.
- Reads: 10M × 50 / 86,400 ≈ 5,787 RPS avg → ≈ 17.4k RPS peak.
- Writes: 10M × 2 / 86,400 ≈ 231 RPS avg → ≈ 694 RPS peak.
- Media: 20M posts/day × 300 KB ≈ 6 TB/day → ≈ 2.2 PB/year raw → object storage + CDN, not DB.
- Metadata: 20M × 1 KB ≈ 20 GB/day → ≈ 7.3 TB/year raw; × 3 replicas × 1.3 index overhead ≈ 28 TB → needs
  partitioning or archival within ~1–2 years; single primary is fine at launch.
- Implication: read path dominates (25:1) → precompute/cache feeds; write path modest.

## Checklist
- [ ] Reads and writes estimated separately; peak factor justified.
- [ ] Large blobs separated from metadata.
- [ ] Growth over retention period, not just day 1.
- [ ] Replication, indexes and headroom included.
- [ ] Concurrency via Little's law for connection pools and thread pools.
- [ ] Each number followed by its architectural implication.
