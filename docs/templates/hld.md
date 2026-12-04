# High-Level Design: <System>

| Status | Draft / Reviewed / Approved | Version | 0.1 | Reviewers | |
|---|---|---|---|---|---|

## 1. Requirements digest
Links to PRD. Architecturally significant requirements (ASRs):
| ASR | Requirement | Why it drives the design |
|---|---|---|

## 2. Capacity estimation (summary — details in capacity.md)
| Metric | Formula | Value | Implication |
|---|---|---|---|
| Peak read QPS | | | |
| Peak write QPS | | | |
| Storage / year | | | |
| Peak egress | | | |
| In-flight requests | QPS × latency | | |

## 3. Alternatives considered
| Criterion (weight) | Option A | Option B | Option C |
|---|---|---|---|
| Meets ASR-1 | | | |
| Operational complexity | | | |
| Cost (launch / 10×) | | | |
| Time to market | | | |
| Reversibility | | | |
**Decision:** … (ADR-000N). **Cost of this choice:** …

## 4. System context (C4 L1)
```mermaid
flowchart LR
  user["Person: User"] --> sys["System: <name>"]
  sys --> ext["External: <dependency>"]
```

## 5. Containers (C4 L2)
```mermaid
flowchart TB
  subgraph sys["<System> (trust boundary)"]
    web["Web app"] --> api["API"]
    api --> db[("PostgreSQL")]
  end
```
| Container | Responsibility | Technology | Why | Scales by |
|---|---|---|---|---|

## 6. Data architecture
Stores, ownership per bounded context, consistency per operation, partitioning key, retention.
| Operation | Consistency | Mechanism |
|---|---|---|

## 7. Key flows
Sequence diagrams for the top flows (see `sequence-diagram.md` template), including failures.

## 8. Cross-cutting concerns
- Security (authn/authz, trust boundaries, data classification) — link threat model.
- Observability (logs, metrics, traces, SLOs).
- Resilience (timeouts, retries, circuit breakers, DLQs, degradation).
- Configuration & secrets.

## 9. Deployment
Link `deployment-architecture.md`.

## 10. Failure analysis
| Component | Failure mode | Detection | Blast radius | Mitigation | RTO/RPO |
|---|---|---|---|---|---|

## 11. Scaling strategy
| Stage | Trigger metric + threshold | Action | Est. cost impact |
|---|---|---|---|
| 10× | | | |
| 100× | | | |

## 12. Cost estimate (order of magnitude, verify with provider calculators)
| Component | Launch $/mo | 10× $/mo | Driver |
|---|---|---|---|

## 13. Risks and open questions

## 14. Review log
| Date | Reviewer (agent/human) | Finding | Resolution |
|---|---|---|---|
