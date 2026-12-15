---
name: engineering-orchestrator
description: Entry point for the full engineering lifecycle — inspect project state and inputs, determine phase, load persistent decisions and assumptions, coordinate product-discovery, system-architecture, implementation skills and reviewer agents, track artifact dependencies, run bounded review remediation, escalate consequential decisions, and resume after interruption without relying on chat memory. Use for /engineering-orchestrator, starting or resuming a project, architecture approval packages, change-impact analysis, or progressive LLD before implementation.
argument-hint: "[objective or resume]"
---

# Engineering orchestrator

Thin coordinator: **do not** duplicate specialist skills. Persist progress in `docs/engineering/` and
machine-readable architecture in `docs/architecture/baseline/baseline.json`.

## First actions (every invocation)

1. Read `docs/engineering/project-state.json`, `decisions.json`, `assumptions.json`,
   `artifact-dependencies.json`, `findings.json`, and `approvals.md`.
2. Scan supplied sources (PRD, code, OpenAPI, schemas, Figma exports, manuals) **before** asking questions.
3. Run `python3 scripts/engineering/cli.py validate --project . --target all` — fix structural issues first.
4. State current `lifecycle.phase`, blockers (`outstandingHumanDecisions`), and parallel `nextActions`.

## Lifecycle map (delegate to skills)

| Phase | Primary skill / agents |
|---|---|
| DISCOVERY → REQUIREMENTS_DRAFT | `/product-discovery` |
| ARCHITECTURE_DRAFT | `/system-architecture` (HLD + critical LLD only) |
| INTERNAL_REVIEW | `architecture-reviewer`, `database-reviewer`, `security-reviewer`, `performance-reviewer` |
| HUMAN_DECISION_REQUIRED | Present decision package only; continue independent work |
| ARCHITECTURE_APPROVED | Human freezes baseline via `cli.py approve-baseline --approver <name>` (never AI) |
| COMPONENT_DESIGN | Progressive `lld-<component>.md` within baseline |
| IMPLEMENTATION | `/backend-engineering`, `/frontend-engineering` |
| VERIFICATION | `/verification` + `verification-agent` |
| PRODUCTION_READINESS | `/production-readiness` |

Record phase changes: `python3 scripts/engineering/cli.py transition --project . --to <PHASE>`.

## Decision authority

| Class | Behaviour |
|---|---|
| AUTONOMOUS | Decide; append `decisions.json`; no stop |
| RECOMMENDATION | Record; include in summaries |
| HUMAN_APPROVAL_REQUIRED | Add ID to `outstandingHumanDecisions`; do not block unrelated streams |
| EXPLICIT_OPERATION_APPROVAL | Hooks enforce; link approval to operation ID in `approvals.md` |

Do not re-ask for approvals already recorded for the same scope. Silence is **not** approval for human classes.

## Assumptions

Unknown NFRs (e.g. traffic): add `assumptions.json` with low/base/high scenarios and proceed on reversible
paths. Ask only when the answer changes business outcome, security posture, or irreversible spend.

Tag sources: `user`, `document`, `research`, `inferred`.

## Architecture baseline & consistency

- HLD and LLDs must reference `baseline.version` and component IDs from `baseline.json`.
- Material deviation: draft ADR, run `cli.py impact`, set affected artifacts to `NEEDS_REVIEW` / `STALE`.
- Validate: `cli.py validate --target baseline` and `--target lld` for each `lld-*.md` (JSON frontmatter).

## Consolidated architecture approval package (single gate)

After internal review + remediation (≤ `reviewPolicy.maxRemediationRounds`), present **one** package:

- Recommended architecture + diagrams (from HLD)
- Baseline version and key boundaries
- Capacity assumptions (link assumptions IDs)
- Review summary from `findings.json` (critical/high resolved or explicitly accepted)
- Outstanding `HUMAN_APPROVAL_REQUIRED` items with scope
- Human records approval only with:
  `python3 scripts/engineering/cli.py approve-baseline --project . --approver "<human>"`
- Routine component LLDs afterward do not need full re-approval if they validate against the frozen baseline

## Review coordination

See `references/review-remediation.md`. Store findings in `findings.json` fields:
`findingId`, `reviewer`, `severity`, `evidence`, `affectedArtifact`, `failureScenario`,
`recommendation`, `remediationStatus`, `verificationEvidence`, `humanDecisionRequired`.

After remediation, re-invoke the **same** reviewer agent; do not weaken findings to pass.

## Experience retrieval

Before architecture or risky implementation, run `/engineering-experience` or:
`python3 scripts/engineering/cli.py --template $AI_ENGINEERING_TEMPLATE experience --tags <relevant>`.
Pass only relevant entries into the specialist skill prompt — never load the full library.

## Progressive LLD

Do not block implementation on exhaustive LLD for every component. Require detailed LLD for high-risk
components (payments, auth, data migration, fan-out, concurrency) before coding.

## Hand-off conventions

Update `artifact-dependencies.json` when creating PRD, HLD, LLD, OpenAPI, DB design.
Bump artifact `version` when content changes; run `cli.py impact` for downstream list.

## References

- `references/review-remediation.md` — bounded remediation and exit criteria
- `references/decision-records.md` — JSON fields aligned with ADR template