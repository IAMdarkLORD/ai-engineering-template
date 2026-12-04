---
name: production-readiness
description: Prepare and review systems for production — Docker images, AWS infrastructure, Terraform/IaC, CI/CD pipelines, secrets management, authentication/authorization, OWASP practices, logging/metrics/tracing with OpenTelemetry, Prometheus and Grafana, SLIs/SLOs and alerting, incident response and runbooks, backups, disaster recovery, canary releases and rollbacks. Use before a first deploy, when writing infrastructure or pipelines, defining SLOs/alerts, or running a production readiness review.
argument-hint: "[service or release to assess]"
---

# Production Readiness

Production is where assumptions get tested. This skill prepares deployable, observable, recoverable
systems — **it never deploys to production or applies infrastructure without explicit approval.**

## Workflow
1. **Readiness review** using `docs/templates/production-readiness-checklist.md` (or the checklist
   below). Mark each item PASS / FAIL / N/A with evidence links.
2. **Containerise** (`references/containers-iac-cicd.md`): multi-stage build, minimal non-root image,
   pinned base digest, health endpoints, graceful shutdown, no secrets in layers, image scanning.
3. **Infrastructure as code** (Terraform): modules per concern, remote state with locking, separate
   state per environment, least-privilege IAM, `terraform fmt`/`validate`/`plan` in CI;
   `apply` only after a reviewed plan and approval. Never `destroy` without explicit approval.
4. **CI/CD:** build once, promote the same artifact; stages: lint → unit → build → integration →
   security scans (SAST, dependencies, secrets, image) → deploy to staging → smoke/E2E → manual
   approval → progressive prod rollout → automated rollback on SLO burn.
5. **Secrets & identity:** secret manager (AWS Secrets Manager/SSM Parameter Store/Vault), workload
   identity (IAM roles, GitHub OIDC → AWS) instead of long-lived keys, rotation plan.
6. **Security baseline:** OWASP ASVS L2 controls, OWASP Top 10 / API Top 10 review, security headers,
   TLS everywhere, WAF/rate limits on public endpoints, dependency and image CVE gates, audit logging
   for admin/sensitive actions. Run the `security-reviewer` agent.
7. **Observability** (`references/observability-slo.md`): OpenTelemetry traces/metrics/logs, RED
   dashboards per service, USE for infrastructure, business KPIs; structured logs with trace IDs and
   no PII/secrets.
8. **SLIs/SLOs & alerting:** SLOs from user journeys (`docs/templates/sli-slo.md`); alert on
   error-budget burn rate (multi-window), not on CPU; every page has a runbook link.
9. **Incident readiness:** on-call, severity levels, runbooks (`docs/templates/incident-runbook.md`),
   status communication, blameless post-incident review template.
10. **Backup & DR:** automated backups + PITR, encrypted, cross-account/region copy if RPO requires;
    **restore tested** (date and duration recorded); DR strategy matched to RPO/RTO.
11. **Release safety:** feature flags, canary/blue-green with automated analysis, backward-compatible
    DB migrations (expand/contract), one-command rollback, deploy freeze rules.

## Production readiness checklist (summary)
- [ ] Health (liveness/readiness), graceful shutdown, resource limits set.
- [ ] Config externalised; secrets from a manager; no secrets in repo/images/logs.
- [ ] AuthN/AuthZ enforced; security review done; dependency/image scans clean or risk-accepted.
- [ ] Logs structured + correlated; metrics (RED/USE) + dashboards; traces across services.
- [ ] SLOs defined; burn-rate alerts route to on-call with runbooks.
- [ ] Load test at expected peak passed (`/performance-engineering`) with headroom.
- [ ] Backups automated; restore tested; RPO/RTO documented and achievable.
- [ ] IaC reviewed; plan approved; environments reproducible.
- [ ] CI/CD gates enforce tests and scans; artifact promotion; rollback tested.
- [ ] Migrations backward compatible; rollback path documented.
- [ ] Cost alarms/budgets configured.

## Approval gates (always ask first)
`terraform apply|destroy`, any production deploy, DNS changes, IAM changes, database restores into
existing environments, deleting backups/log groups/buckets, rotating shared secrets.

## Deliverables
Dockerfile, Terraform modules, CI workflow, SLO doc, dashboards/alerts as code, runbooks, DR plan,
completed readiness checklist with evidence.

## References
- `references/containers-iac-cicd.md`
- `references/observability-slo.md`
