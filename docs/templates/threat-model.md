# Threat Model: <System / feature>

| Date | Participants | Scope | Method |
|---|---|---|---|
| | | | STRIDE per element |

## 1. System and data-flow diagram (with trust boundaries)
```mermaid
flowchart LR
  user((User)) -->|HTTPS| edge[WAF/CDN]
  subgraph tb1["Trust boundary: VPC"]
    edge --> api[API] --> db[(DB)]
  end
  api -->|HTTPS| psp[Payment provider]
```

## 2. Assets and data classification
| Asset | Classification | Where stored | Who can access |
|---|---|---|---|

## 3. Threats (STRIDE)
| ID | Element | Category | Threat | Likelihood | Impact | Mitigation | Status / test |
|---|---|---|---|---|---|---|---|
| T1 | API | Spoofing | Stolen JWT reused | M | H | short TTL, audience check, revoke on logout | |
| T2 | API | Elevation | BOLA: access other user's order | H | H | owner check in service + test | |
| T3 | DB | Info disclosure | SQL injection | L | H | parameterised queries, SAST | |
| T4 | API | DoS | Expensive search abuse | M | M | rate limit, query cost caps | |

## 4. OWASP ASVS mapping (target level: L1 / L2 / L3)
| ASVS chapter | Requirement IDs relevant | Status |
|---|---|---|

## 5. Residual risks and acceptance
| Risk | Accepted by | Date | Review date |
|---|---|---|---|
