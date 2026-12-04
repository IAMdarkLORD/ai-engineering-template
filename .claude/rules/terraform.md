---
paths:
  - "**/*.tf"
  - "**/*.tfvars"
---
# Terraform rules

- Pin provider and module versions. Remote state with locking; one state per environment.
- No secrets in `.tf`/`.tfvars`; read from Secrets Manager/SSM or CI OIDC.
- Least-privilege IAM; no `*` actions/resources without a written justification.
- Allowed without approval: `terraform fmt`, `validate`, `plan` (against non-prod).
  Requires approval: `apply`, `destroy`, `import`, `state rm|mv`. Never `-auto-approve` locally.
