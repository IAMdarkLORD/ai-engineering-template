# Engineering system — implementation specification

Template-maintainer reference for the experience-driven, stateful engineering layer added in v2.0.0.
Generated projects use `docs/engineering/` and `/engineering-orchestrator`; they do not copy this folder.

## Problem statement

The v1 template provided excellent skills, reviewers, and hooks but relied on conversational memory
for lifecycle progress, repeated approval gates, and implicit traceability between PRD → HLD → LLD.
That caused redundant questions, HLD/LLD drift, and fragile resumption after context loss.

## Existing architecture (preserved)

| Layer | Role |
|---|---|
| `global/skills/*` | Repeatable engineering workflows |
| `global/agents/*` | Independent reviewers and verification |
| `docs/templates/*` | Human-readable artifact templates |
| `scripts/claude-hooks/*` | Deterministic safeguards |
| `scripts/template/template_tool.py` | Init, sync, verify |
| `evals/*` | Capability measurement |

## Proposed system architecture

```
User /engineering-orchestrator
        │
        ├─ reads docs/engineering/project-state.json (+ decisions, assumptions, dependencies)
        ├─ selects phase-appropriate global skills (discovery, architecture, …)
        ├─ retrieves global/experience/ via engineering-experience skill (tags, not full library)
        ├─ invokes reviewer agents; records structured findings
        ├─ runs scripts/engineering/cli.py validate | impact | transition
        └─ persists state + markdown summaries (not chat memory)
```

**Source of truth:** project repository files. **Transient:** `.verification/`, optional
`.engineering/runs/` (git-ignored).

## Lifecycle state machine

Phases (enum in `project-state.json`):

`DISCOVERY` → `REQUIREMENTS_DRAFT` → `ARCHITECTURE_DRAFT` → `INTERNAL_REVIEW` →
`HUMAN_DECISION_REQUIRED` (optional) → `ARCHITECTURE_APPROVED` → `COMPONENT_DESIGN` →
`IMPLEMENTATION` → `VERIFICATION` → `PRODUCTION_READINESS` → `COMPLETE`

Invalid transitions are rejected by `scripts/engineering/cli.py transition`.
Phases may be skipped when `project-state.json` records `skippedPhases` with rationale.

## Decision authority matrix

| Class | Examples | Agent behaviour |
|---|---|---|
| `AUTONOMOUS` | Naming, reversible library choice within baseline | Decide, record in `decisions.json`, proceed |
| `RECOMMENDATION` | Caching TTL, index choice | Record, continue work; surface in approval package |
| `HUMAN_APPROVAL_REQUIRED` | Scope, privacy, major security, irreversible arch | Block only dependent work; continue independent streams |
| `EXPLICIT_OPERATION_APPROVAL` | push, deploy, DROP TABLE | Hooks + orchestrator; never infer from silence |

Approvals are stored in `approvals.md` and `decisions.json` entries with `approvalHistory`.

## Data models

See `schemas/` in this directory. Runtime copies live in each project's `docs/engineering/`.

## Artifact dependency model

`artifact-dependencies.json` lists nodes (`artifactId`, `version`, `status`, `upstreamVersions`,
`requirementRefs`, `adrRefs`, `baselineVersion`). Validators detect broken links and stale downstream
artifacts when upstream `version` increments.

## Experience lifecycle

Records in `global/experience/` with `validationStatus`: `PROPOSED` | `VERIFIED` | `PROJECT_SPECIFIC` |
`REJECTED`. Promotion to `VERIFIED` requires evidence — never auto-promote AI-generated text.

## Review / remediation lifecycle

1. Orchestrator selects reviewers by phase and artifacts.
2. Findings land in `docs/engineering/findings.json` (structured).
3. Routine fixes applied autonomously; bounded by `reviewPolicy.maxRemediationRounds` in project state.
4. `verification-agent` re-runs checks; evidence in `.verification/`.
5. Architecture approval package consolidates reviews (see orchestrator skill).

## Integration

- **system-architecture:** produces HLD/LLD tied to `docs/architecture/baseline/baseline.json`.
- **product-discovery:** writes requirements version into state.
- **Hooks:** unchanged; operational approvals remain hook-enforced.
- **template_tool.py `init`:** scaffolds `docs/engineering/` and baseline directory.
- **verify:** runs engineering unit tests + optional `--project` state validation.

## Security

State files must not contain secrets. Experience library is global and must not include proprietary data.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| State/schema drift | Version field + deterministic validators in CI |
| Orchestrator becomes mega-prompt | Thin skill; delegates to existing skills |
| False autonomy | Authority classes + hooks for destructive ops |
| Stale docs | Dependency registry + `impact` command |

## Implementation sequence

Delivered in v2.0.0: schemas, CLI, orchestrator skill, experience seed set, workflow eval fixtures,
template init integration, documentation.

## Acceptance criteria

Mapped to the mission checklist in the pull request / release notes; verified via
`python3 scripts/engineering/tests/test_engineering.py` and `template_tool.py verify`.