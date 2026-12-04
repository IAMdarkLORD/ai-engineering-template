# Production Readiness Checklist: <Service> — <release>

Mark each: PASS / FAIL / N/A, with an evidence link (log, dashboard, PR, doc).

## Architecture & design
- [ ] HLD/LLD approved; ADRs recorded; independent architecture review done
- [ ] Failure analysis complete; dependencies have timeouts, retries (idempotent only), circuit breakers

## Code quality & testing
- [ ] `scripts/verify.sh full` PASS on release commit (evidence: …)
- [ ] Critical journeys covered by E2E tests
- [ ] Contract tests for all consumers/providers

## Security
- [ ] Threat model current; security review complete; high findings fixed
- [ ] Dependency, image and secret scans clean or risk-accepted
- [ ] AuthN/AuthZ (object-level) tested; admin actions audited
- [ ] Secrets in secret manager; rotation documented

## Performance & capacity
- [ ] Load test at expected peak met SLOs (evidence: …)
- [ ] Autoscaling configured and tested; headroom ≥ 30%
- [ ] Capacity plan for 6–12 months

## Observability
- [ ] Structured logs with trace IDs; no PII/secrets in logs
- [ ] RED/USE dashboards; business KPIs
- [ ] SLOs defined; burn-rate alerts route to on-call; runbooks linked

## Data
- [ ] Migrations backward compatible; reviewed
- [ ] Backups + PITR enabled; restore tested on YYYY-MM-DD (actual RTO: …)
- [ ] Data retention & deletion implemented

## Release & operations
- [ ] CI/CD gates enforced; artifact immutable and promoted
- [ ] Canary/rolling strategy and automated rollback criteria
- [ ] Rollback tested; feature flags/kill switches for risky features
- [ ] On-call rota, escalation, incident process; status page
- [ ] Cost budget alarms configured

## Sign-off
| Role | Name | Date |
|---|---|---|
