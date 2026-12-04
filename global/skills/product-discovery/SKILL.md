---
name: product-discovery
description: Turn a vague product idea into a PRD, functional and non-functional requirements, personas, user journeys, business rules, user stories with acceptance criteria, edge cases and an MVP cut. Use when the user describes an app idea, asks for a PRD, requirements, user stories, acceptance criteria, or scoping of an MVP, or before architecture work on a new product.
argument-hint: "[product idea or path to notes]"
---

# Product Discovery

Goal: produce requirements that an architect can estimate from and a tester can verify against.
Never invent business facts silently — every assumption is labelled and listed.

## When to use
- A new product or major feature is described in loose terms.
- Before `/system-architecture` on anything non-trivial (architecture needs NFRs and numbers).
- Skip for small, well-specified changes.

## Workflow

1. **Restate the idea** in 3–5 sentences: problem, who has it, why now, what success looks like.
2. **Interrogate gaps.** Ask at most 5–8 high-leverage questions in one batch (see
   `references/discovery-questions.md`). If the user wants you to proceed without answers, make explicit
   assumptions, tag them `ASSUMPTION-n`, and continue.
3. **Business objectives & metrics.** 2–4 objectives, each with a measurable KPI (activation, retention,
   GMV, latency-to-value). Distinguish North Star from guardrail metrics.
4. **Actors & personas.** Human personas (goals, frustrations, context, device) and system actors
   (admin, payment provider, scheduler, partner API).
5. **User journeys.** For each primary persona map the end-to-end journey: trigger → steps → outcome,
   including the unhappy paths (failure, abandonment, retry). Render as a Mermaid `journey` or
   `flowchart`.
6. **Functional requirements.** Numbered `FR-x`, grouped by capability, each testable ("The system
   shall…"). Mark MoSCoW priority.
7. **Non-functional requirements.** Numbered `NFR-x` with numbers: users (DAU/MAU, peak concurrency),
   read/write mix, latency targets (p95/p99), availability (e.g. 99.9% = 43.8 min/month), durability,
   data retention, RPO/RTO, compliance (GDPR, PCI, HIPAA), accessibility (WCAG 2.2 AA), supported
   platforms, localisation, cost ceiling. If unknown, propose a range and tag it as an assumption.
8. **Business rules.** `BR-x`: invariants, state machines (Mermaid `stateDiagram-v2`), limits,
   permissions, pricing/refund rules, time zones, idempotency of money/inventory movements.
9. **User stories.** `US-x`: "As a <persona>, I want <capability>, so that <outcome>", linked to FRs.
10. **Acceptance criteria.** Given/When/Then per story, including at least one negative and one edge
    case. Criteria must be automatable.
11. **Edge cases & abuse cases.** Concurrency (double submit, two users same seat), empty/huge inputs,
    offline/poor network, timezone/DST, deleted/blocked users, abuse/spam/fraud, partial failures.
12. **MVP vs later.** A table: capability → MVP / v1.1 / later → reason. MVP must still meet the
    must-have NFRs (security, data integrity) even if scale targets are smaller.
13. **Open questions, assumptions, risks.** Consolidated list with owner and impact.

## Deliverables (write to `docs/product/` if the project has a docs folder)
- `PRD.md` — use `docs/templates/prd.md` when present, else the structure above.
- Requirements (FR/NFR/BR tables) — inside the PRD or `requirements.md`.
- User stories + acceptance criteria — `user-stories.md`.
- Journey maps — Mermaid inside the PRD.

## Quality checklist
- [ ] Every FR is testable and traceable to at least one user story.
- [ ] Every NFR has a number and a unit (or is marked as an assumption with a proposed range).
- [ ] Peak load, data growth and retention are stated — architecture cannot start without them.
- [ ] Unhappy paths exist for every primary journey.
- [ ] Each story has ≥1 negative acceptance criterion.
- [ ] MVP scope is explicit, with deferred items listed and justified.
- [ ] Assumptions and open questions are listed, not buried.
- [ ] No solution/technology decisions sneaked into requirements (those belong in architecture).

## Hand-off
Finish by summarising the numbers architecture needs (users, peak RPS assumptions, data sizes,
latency/availability targets) and suggest `/system-architecture` as the next step. Pause for user
approval of scope before architecture for substantial products.
