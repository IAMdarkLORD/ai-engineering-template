# PRD: <Product / Feature name>

| Field | Value |
|---|---|
| Status | Draft / In review / Approved |
| Owner | <name> |
| Last updated | YYYY-MM-DD |
| Related | ADRs, HLD, designs |

## 1. Problem and context
What problem, for whom, evidence it exists, why now.

## 2. Objectives and success metrics
| Objective | KPI | Baseline | Target | Guardrail metric |
|---|---|---|---|---|

## 3. Personas and actors
| Persona / actor | Goals | Pain points | Context (device, frequency) |
|---|---|---|---|

## 4. User journeys
```mermaid
journey
  title <Primary journey>
  section Discover
    Find product: 4: Shopper
  section Purchase
    Pay: 3: Shopper
    Payment fails, retries: 2: Shopper
```
Unhappy paths for each journey: …

## 5. Functional requirements
| ID | Requirement ("The system shall…") | Priority (MoSCoW) | Stories |
|---|---|---|---|
| FR-1 | | Must | US-1 |

## 6. Non-functional requirements
| ID | Category | Requirement (with number + unit) | Source / assumption |
|---|---|---|---|
| NFR-1 | Scale | DAU at launch / 12 months; peak factor | ASSUMPTION-1 |
| NFR-2 | Latency | p95 < … ms, p99 < … ms for … | |
| NFR-3 | Availability | …% monthly | |
| NFR-4 | Durability / RPO / RTO | | |
| NFR-5 | Security / compliance | | |
| NFR-6 | Accessibility | WCAG 2.2 AA | |
| NFR-7 | Data retention | | |
| NFR-8 | Cost ceiling | | |

## 7. Business rules
| ID | Rule | Enforcement point |
|---|---|---|
| BR-1 | | DB constraint / domain / API |

State machines:
```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Active
```

## 8. User stories and acceptance criteria
### US-1: <title>
As a <persona>, I want <capability>, so that <outcome>. (FR-1)
- **AC1** Given … When … Then …
- **AC2 (negative)** Given … When … Then …
- **AC3 (edge)** Given … When … Then …

## 9. Edge cases and abuse cases
Concurrency, empty/huge input, offline, time zones, deleted users, fraud/spam, partial failures.

## 10. Scope
| Capability | MVP | Next | Later | Reason |
|---|---|---|---|---|

Out of scope: …

## 11. Assumptions, open questions, risks
| ID | Type | Description | Owner | Impact if wrong |
|---|---|---|---|---|
