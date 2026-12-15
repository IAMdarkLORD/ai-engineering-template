---
name: system-architecture
description: Design and review software architecture — HLD, LLD, C4 diagrams, DDD boundaries, monolith vs modular monolith vs microservices, event-driven design, distributed data (consistency, replication, sharding, caching, queues, distributed transactions), capacity estimation with real arithmetic, failure analysis, cloud/network/security architecture, cost estimation and ADRs. Use when designing a new system or major feature, choosing technologies, estimating scale, producing HLD/LLD/diagrams, or answering "how would we build X at scale".
argument-hint: "[system or feature to design]"
---

# System Architecture

Architecture is a set of justified trade-offs against stated requirements. Every component must trace to
a requirement; every number must show its arithmetic; every choice must name what it costs.

**Anti-defaults.** Do not reach for microservices, Kafka, Redis, Kubernetes, NoSQL or multi-region
because they are popular. Start from a modular monolith on PostgreSQL and add a component only when a
requirement or a calculation demands it. Write down the trigger that would justify the next step up.

## Inputs required
FRs, NFRs with numbers (users, peak factor, latency, availability, retention, RPO/RTO), constraints
(budget, team, deadline, compliance). If missing, run `/product-discovery` or record assumptions
explicitly as `ASSUMPTION-n`. Ask only when the answer changes security, cost, or an irreversible
decision. When `/engineering-orchestrator` invoked this skill, return those items instead of opening
a confirmation gate.

## Orchestrator integration (return structured hand-off)
When `/engineering-orchestrator` delegates here, end with: `phaseComplete`, `artifactsWritten`,
`decisionIds`, `findingsSummary`, `blockers`, `recommendedNextPhase`. Do **not** request consolidated
architecture approval — the orchestrator owns the single approval package and `approve-baseline` CLI step.

## Workflow (produce each artifact)

The consolidated architecture approval is the orchestrator's gate. When this skill is invoked on its
own, pause once for the user to confirm the architectural direction in step 4. Do not add further
approval stops for each artifact.

1. **Requirements digest.** Restate FRs and NFRs as a table; identify the 3–5 architecturally
   significant requirements (ASRs) that will drive the design (e.g. "fan-out to 10k followers in < 5 s",
   "no double-booking under 50k concurrent buyers").
2. **Capacity estimation** — `references/capacity-estimation.md`. Compute average & peak QPS (reads and
   writes separately), concurrent connections, storage per day/year with replication and indexes,
   bandwidth in/out, cache working-set size, message throughput. Use
   `python3 ${CLAUDE_SKILL_DIR}/scripts/capacity.py` for repeatable calculations and paste its output.
   State the result as orders of magnitude and what they imply ("~2k write QPS fits a single PostgreSQL
   primary with headroom; 40 TB/yr of media does not belong in the DB").
3. **Domain model & boundaries.** Event-storm the core flows; identify bounded contexts, aggregates and
   their invariants, and the context map (upstream/downstream, ACL, shared kernel). Boundaries become
   modules first, services only if justified. See `references/architecture-styles.md`.
4. **Alternatives (≥2, usually 3).** E.g. modular monolith vs. monolith + async workers vs. services.
   Compare in a table against the ASRs: complexity, operability, latency, consistency, cost, team fit,
   time-to-market, reversibility. Recommend one and record in `decisions.json`. When run **standalone**,
   pause for user confirmation of direction. When run **via `/engineering-orchestrator`**, return the
   recommendation and trade-offs to the orchestrator — do not open a separate architecture approval gate.
5. **HLD.** C4 Context and Container diagrams (Mermaid — see `references/diagrams.md`), data stores and
   why, sync vs async interactions, API style (REST/gRPC/GraphQL/WebSocket), caching layers, messaging,
   identity & trust boundaries, deployment topology (regions/AZs), observability. Use
   `docs/templates/hld.md` when present.
6. **Data architecture.** ER diagram (`erDiagram`), access patterns → indexes, consistency per
   operation (strong vs eventual; read-your-writes), partitioning/sharding key and its hot-spot risk,
   replication & failover, retention/archival, migrations strategy. See `references/distributed-data.md`.
7. **Critical flows.** Sequence diagrams for the top 3–5 flows, including failure branches, retries,
   timeouts, idempotency keys and compensation.
8. **LLD** for the riskiest components: module/package structure, class/interface responsibilities,
   API contracts (OpenAPI/proto excerpts), schema DDL, state machines, concurrency control (optimistic
   vs pessimistic locking, `SELECT … FOR UPDATE SKIP LOCKED`, unique constraints), error model. Use
   `docs/templates/lld.md`.
9. **Failure analysis.** FMEA-style table: component → failure mode → detection → blast radius →
   mitigation (timeout, retry with jitter, circuit breaker, bulkhead, DLQ, fallback, degrade) → RTO/RPO.
   Include dependency outages, poison messages, thundering herd, cache stampede, split brain, region loss.
   See `references/reliability-security-cost.md`.
10. **Security architecture.** Trust boundaries on the container diagram, authn/authz model, data
    classification and encryption, secrets, tenant isolation, top STRIDE threats → link to threat model.
11. **Deployment & network.** Deployment diagram: VPC/subnets, load balancers, CDN, WAF, compute type
    (ECS/EKS/Lambda/EC2 — justify), data store HA, backups, CI/CD path.
12. **Scaling strategy.** Explicit stages: what breaks first at 10× and 100×, the metric that signals
    it, and the planned response (read replicas → caching → partitioning → service extraction).
13. **Cost estimate.** Monthly order-of-magnitude per component at launch and at 10×; name the cost
    drivers (egress, storage, managed DB size, NAT gateways). Mark prices as estimates to verify against
    the provider's current pricing page.
14. **ADRs.** One ADR per significant decision (`docs/templates/adr.md`): context, options, decision,
    consequences, revisit trigger.
15. **Independent review.** Invoke the `architecture-reviewer` agent (and `database-reviewer`,
    `security-reviewer`, `performance-reviewer` where relevant) on the produced documents. Record
    findings and resolutions. Set `reviewScope` on the baseline (`persistence`,
    `authenticationOrSensitiveData`, `performanceSensitive`, `exhaustiveLldRequired`). A true flag
    requires that reviewer. A false flag does not hide the same concern in the HLD or an ADR.
    Prefer `/engineering-orchestrator` for a **single consolidated approval package** after bounded
    remediation instead of multiple conversational gates.
16. **Architecture baseline.** Maintain `docs/architecture/baseline/baseline.json` (component IDs, data
    ownership, interfaces, constraints, `reviewScope`). Reviewer reports store SHA-256 fingerprints.
    The baseline fingerprint covers design fields and excludes approval metadata. HLD/LLD reference
    baseline version; material deviations require ADR + impact analysis
    (`python3 scripts/engineering/cli.py impact`) and a new review of the changed artifacts.

## Deliverables
`docs/architecture/`: `baseline/baseline.json`, `hld.md`, `lld-<component>.md`, `capacity.md`,
`failure-analysis.md`, `deployment.md`, `cost.md`, `adr/NNNN-*.md`; diagrams embedded as Mermaid.
Keep diagrams, baseline, and prose consistent — if you change one, change the others in the same edit.

## Quality checklist
- [ ] Every component traces to a requirement or a calculation; nothing is there "for scale" alone.
- [ ] Capacity numbers show the formula, inputs and units; peak ≠ average.
- [ ] ≥2 alternatives compared with an explicit recommendation and the cost of the choice.
- [ ] Consistency model stated per critical operation; idempotency for every retried write.
- [ ] Every sync call has a timeout; every retry has backoff + jitter + a cap; every queue has a DLQ.
- [ ] Hot keys / hot partitions and celebrity/fan-out cases addressed where relevant.
- [ ] Failure table covers each external dependency and each data store.
- [ ] Security boundaries, authn/authz, PII handling and secrets are explicit.
- [ ] C4 context + container, ≥1 sequence, ER, and deployment diagrams exist and match the text.
- [ ] Scaling triggers and next steps are measurable (metric + threshold).
- [ ] Costs are labelled as estimates with assumptions.
- [ ] ADRs exist for each irreversible or expensive decision.
- [ ] Independent review performed and findings resolved or accepted with rationale.

## References
- `references/capacity-estimation.md` — formulas, reference numbers, worked example.
- `references/architecture-styles.md` — monolith → services decision guide, DDD, event-driven, API styles.
- `references/distributed-data.md` — consistency, replication, sharding, caching, queues, sagas/outbox.
- `references/reliability-security-cost.md` — failure patterns, HA, security architecture, cost.
- `references/diagrams.md` — Mermaid templates for C4, sequence, ER, deployment, state.
