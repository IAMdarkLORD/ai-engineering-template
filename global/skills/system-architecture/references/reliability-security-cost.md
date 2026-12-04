# Reliability, security architecture and cost

## Fault-tolerance patterns
| Pattern | Rule |
|---|---|
| Timeouts | Every network call has one; total budget < caller's timeout (deadline propagation) |
| Retries | Only idempotent ops; exponential backoff + full jitter; max attempts; retry budget per client |
| Circuit breaker | Open on error-rate/latency threshold; half-open probes; fallback defined (Resilience4j) |
| Bulkheads | Separate pools per dependency so one slow dependency can't exhaust all threads |
| Rate limiting / load shedding | Protect the core; return 429/503 with `Retry-After`; prioritise critical traffic |
| Graceful degradation | Define what is turned off first (recommendations before checkout) |
| Health checks | Liveness (process ok) ≠ readiness (can serve); don't include dependencies in liveness |
| Idempotency | Idempotency keys + dedupe store for retried writes |
| DLQ | Every async consumer; alert on depth; replay tooling |

## High availability
- Remove single points of failure: ≥2 instances across ≥2 AZs, managed DB with multi-AZ standby,
  stateless app tier, sessions externalised.
- RPO/RTO drive the DR strategy: backup/restore (hours) → pilot light → warm standby → active-active
  (seconds, very expensive and complex). Most products: multi-AZ + PITR backups + tested restore.
- Availability maths: dependencies in series multiply; 3 services at 99.9% ≈ 99.7%.

## Failure scenarios to analyse (pick those relevant)
DB primary failover; replica lag; cache cluster loss (cold-cache stampede); broker outage; consumer
poison message; third-party API slow (not down); DNS/CDN failure; AZ loss; region loss; bad deploy;
config error; certificate expiry; clock skew; disk full; connection pool exhaustion; retry storm;
thundering herd after outage; noisy tenant; data corruption bug (needs PITR, not replicas).

## Security architecture
- Trust boundaries on diagrams; every boundary crossing authenticated and authorised.
- AuthN: OIDC/OAuth 2.1 via an IdP (Cognito, Keycloak, Auth0); short-lived access tokens; refresh
  rotation; MFA for admins. Service-to-service: mTLS or signed tokens with audience restriction.
- AuthZ: deny by default; object-level checks on every resource access (BOLA is OWASP API #1);
  RBAC/ABAC/ReBAC choice justified; tenant ID enforced in queries (RLS in PostgreSQL for defence in depth).
- Data: classify (public/internal/confidential/restricted); encrypt in transit (TLS 1.2+) and at rest
  (KMS); field-level encryption or tokenisation for highly sensitive fields; minimise PII in logs.
- Secrets: AWS Secrets Manager/SSM/Vault; never in code, images, or env files in git; rotation.
- Supply chain: dependency scanning, SBOM, pinned base images, signed artifacts.
- Threat model: STRIDE per component (`docs/templates/threat-model.md`).

## Cost estimation
- Model per component: compute (instance-hours), managed DB (instance + storage + IOPS + backups),
  cache, broker, object storage (GB-month + requests), CDN/egress (often the largest at scale), NAT
  gateway data processing, logs/metrics ingestion, support plans.
- Give launch and 10× numbers; identify the top 3 cost drivers and one optimisation for each
  (reserved/savings plans, Graviton, lifecycle policies to colder storage, CDN offload, log sampling).
- Always mark as estimates and point to the provider's pricing calculator for verification.

## Sources
- Google SRE Book & Workbook — https://sre.google/books/
- AWS Well-Architected Framework (6 pillars) — https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
- OWASP ASVS — https://owasp.org/www-project-application-security-verification-standard/
- OWASP API Security Top 10 — https://owasp.org/API-Security/
