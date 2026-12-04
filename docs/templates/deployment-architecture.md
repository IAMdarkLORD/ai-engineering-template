# Deployment Architecture: <System>

## Environments
| Env | Purpose | Data | Access | Deploy trigger |
|---|---|---|---|---|
| local | dev | synthetic | dev | manual |
| staging | pre-prod verification | synthetic/masked | team | merge to main |
| prod | users | real | restricted, audited | manual approval |

## Topology
```mermaid
flowchart TB
  dns["Route 53"] --> cdn["CloudFront + WAF"] --> alb["ALB (public subnets, 2+ AZs)"]
  subgraph vpc["VPC"]
    alb --> svc["ECS/EKS service (private subnets, min 2 tasks across AZs)"]
    svc --> db[("RDS PostgreSQL Multi-AZ")]
    svc --> sm["Secrets Manager"]
  end
  svc --> otel["OTel Collector"] --> obs["Prometheus / Grafana / traces / logs"]
```

## Compute
Service, CPU/memory, min/max instances, autoscaling metric and thresholds.

## Network & security
VPC CIDRs, subnets, security groups (least privilege), egress control/NAT, TLS termination, WAF rules.

## Data stores
HA mode, backups/PITR, encryption (KMS), maintenance windows.

## CI/CD path
Build → test → scan → image (immutable tag/digest) → staging → smoke → approval → prod (canary/rolling) → verify → rollback criteria.

## Infrastructure as code
Terraform module/state layout, who can apply, drift detection.

## Rollback
How (redeploy previous digest / flag off), max time, DB compatibility guarantee.
