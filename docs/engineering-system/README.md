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

Phases (enum in `project-state.json`). Class is not the same as position in the list.
`transition` walks every phase between the current phase and the target.

| Phase | Class | Evidence to enter |
|---|---|---|
| DISCOVERY | mandatory | Project state exists |
| REQUIREMENTS_DRAFT | mandatory | Adjacent from discovery |
| ARCHITECTURE_DRAFT | mandatory | `requirementsVersion` above `0.0.0`, or a non-trivial `docs/product/PRD.md` |
| INTERNAL_REVIEW | mandatory | HLD exists, names every baseline component, and each component has a responsibility |
| HUMAN_DECISION_REQUIRED | conditional | Required only while human decisions or approval-gated assumptions are outstanding. Otherwise skippable |
| ARCHITECTURE_APPROVED | mandatory | Approved baseline whose version matches project state, plus a review record the CLI recomputes as `completed_eligible` |
| COMPONENT_DESIGN | conditional | Skippable unless `componentDesignRequired` or `reviewScope.exhaustiveLldRequired` is true |
| IMPLEMENTATION | mandatory | Approved baseline. LLD files as well when component design is required |
| VERIFICATION | mandatory | Approved baseline. Entering this phase does not invent a passing test run |
| PRODUCTION_READINESS | mandatory | `verificationEvidence.status` is `pass` and `logPath` exists and is non-empty. A missing tool is not a pass |
| COMPLETE | mandatory | `readinessCriteriaMet` is true, or `completionExemption` has a human `authorizedBy` and a reason |

`--force` skips only conditional phases that are inactive for this project, and only with
`--skip-reason`. The reason is stored on `lifecycle.skippedPhases`. Mandatory phases cannot be
skipped. `DISCOVERY` → `PRODUCTION_READINESS` is rejected. `ARCHITECTURE_DRAFT` → `IMPLEMENTATION`
is rejected. `HUMAN_DECISION_REQUIRED` → `ARCHITECTURE_DRAFT` remains a rework transition.

`schemaVersion` stays 1. New fields (`verificationEvidence`, `componentDesignRequired`,
`readinessCriteriaMet`, `completionExemption`) are optional. A missing
`architecture-review.json` before `INTERNAL_REVIEW` is treated as `not_started`.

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
artifacts when upstream `version` increments. `impact` exits non-zero for an unknown artifact, an unknown
upstream, a cycle, or a broken dependency, and does not record that run as success. `--dry-run` does
not modify `change-impact.md`. `--artifact` must be the changed artifact or one of its downstream
dependents when `--upstream` is set.

## Experience lifecycle

Records in `global/experience/` with `validationStatus`: `PROPOSED` | `VERIFIED` | `PROJECT_SPECIFIC` |
`REJECTED`. Promotion to `VERIFIED` requires evidence — never auto-promote AI-generated text.

## Review / remediation lifecycle

1. Orchestrator selects reviewers from the baseline: architecture always; database when ownership or
   persistence is declared; security when auth or sensitive data is in the design content; performance
   when NFRs or hot paths are in scope. `reviewScope` can force a reviewer. Exemptions need a human
   `exemptedBy` and a reason. Architecture review cannot be exempted.
2. Each reviewer writes `docs/engineering/reviews/<reviewer>.json` (`method` must be
   `independent-reviewer-agent`). A prose summary does not complete the review.
3. Findings land in `docs/engineering/findings.json`. Empty findings are not proof a review ran.
4. `docs/engineering/architecture-review.json` records status `not_started`, `in_progress`,
   `completed_with_blockers`, or `completed_eligible`. The CLI recomputes that status from the reports.
5. Routine fixes are bounded by `reviewPolicy.maxRemediationRounds`.
6. Open critical findings block approval until remediated. Open high findings block approval unless
   accepted on the finding (`acceptedBy`, `acceptedAt`, `reason`) and listed in `approvals.md`.
7. The orchestrator writes `architecture-approval-package.json` and asks the human to approve or reject.
   Consent is the exact phrase `APPROVE BASELINE <version>` passed as `--attest`. `--approver` is an
   attested name. The CLI does not authenticate it. There is no `--yes` and no environment bypass.
8. `approve-baseline` journals `approval-journal.json` and replaces baseline, project state, and
   `approvals.md` so a crash can be retried without a duplicate audit row. Success is reported only
   when baseline version and `architectureBaselineVersion` agree. A malformed journal is unrecoverable
   until a person repairs it. The journal is removed after a consistent approval.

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