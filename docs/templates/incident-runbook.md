# Runbook: <Alert / failure scenario>

| Service | Severity | Owner | Last tested |
|---|---|---|---|

## Symptoms
What the alert says; what users experience.

## Dashboards and queries
- Dashboard: <link>
- Logs: `<query>`
- Traces: `<query>`

## Immediate mitigation (do first, investigate later)
1. Check recent deploys/config changes → roll back if correlated: `<exact command>`
2. Disable feature flag `<flag>` if applicable.
3. Scale out / fail over: `<exact command>` (requires approval in prod)

## Diagnosis
| Check | Command / query | Expected | If not |
|---|---|---|---|

## Recovery and verification
Steps to restore normal service and how to confirm (SLI back within target for 30 min).

## Communication
Channel, status page update template, cadence (every 30 min for SEV1/2).

## Escalation
| Level | Who | When |
|---|---|---|

## Post-incident
Blameless review within 5 working days: timeline, impact (users, duration, budget burned),
contributing factors, what went well, action items (owner, due date).
