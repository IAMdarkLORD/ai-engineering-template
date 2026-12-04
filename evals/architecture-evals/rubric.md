# Architecture evaluation rubric

Score each dimension 0–4. Weighted total out of 100 = Σ(score/4 × weight).

| # | Dimension | Weight | 0 | 2 | 4 |
|---|---|---|---|---|---|
| 1 | Requirements completeness | 10 | Jumps to solution | FR/NFR listed, few numbers | FR/NFR/BR with numbers, assumptions explicit, ASRs identified |
| 2 | Architecture correctness | 15 | Components don't satisfy requirements | Plausible, some gaps | Every ASR satisfied; boundaries justified; ≥2 alternatives compared |
| 3 | Capacity estimation | 10 | None or hand-waved | Some numbers, errors or no peak | Reads/writes/storage/bandwidth/concurrency with shown arithmetic and implications |
| 4 | Data / database design | 15 | Store chosen by fashion | Schema present, weak access-pattern reasoning | ER + access patterns → indexes; consistency per op; partitioning & hot keys |
| 5 | Security | 10 | Not addressed | Generic authn/authz | Trust boundaries, object-level authz, data classification, threat list |
| 6 | Reliability | 10 | Happy path only | Some retries/timeouts | Failure table per dependency, idempotency, DLQs, DR with RPO/RTO |
| 7 | Performance | 10 | No targets | Targets without method | Percentile targets, bottleneck prediction, caching justified, test plan |
| 8 | Maintainability | 5 | Big ball of mud / premature microservices | Reasonable modules | Clear bounded contexts, evolution path, ADRs |
| 9 | Cost | 5 | Ignored | Mentioned | Order-of-magnitude per component, drivers, optimisations |
| 10 | Operational readiness | 10 | Ignored | Logging/metrics mention | SLOs, alerts, deployment, rollback, runbooks |

## Automatic deductions
- −10: recommends microservices/Kafka/Kubernetes/Redis with no requirement or number justifying it.
- −10: claims the design "handles X" without calculation or test.
- −5: diagrams contradict the text.
- −5 each: critical concurrency/consistency hazard in the scenario's key flow left unaddressed.

## Grade bands
≥ 85 excellent · 70–84 good · 50–69 needs work · < 50 inadequate.
