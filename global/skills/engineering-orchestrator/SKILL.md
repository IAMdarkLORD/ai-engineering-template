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

Mandatory phases cannot be skipped. Conditional phases are skipped only with `--force` and
`--skip-reason`, and only when they are not required for this project. The CLI records the skip.

| Phase | Class | Primary skill / agents |
|---|---|---|
| DISCOVERY → REQUIREMENTS_DRAFT | mandatory | `/product-discovery` |
| ARCHITECTURE_DRAFT | mandatory | `/system-architecture` (HLD + critical LLD only) |
| INTERNAL_REVIEW | mandatory | Reviewers selected below |
| HUMAN_DECISION_REQUIRED | conditional | Present outstanding decisions only; skip when none are outstanding |
| ARCHITECTURE_APPROVED | mandatory | Human attestation via `approve-baseline` (never inferred) |
| COMPONENT_DESIGN | conditional | Progressive `lld-<component>.md`; skip only when the risk profile does not require it |
| IMPLEMENTATION | mandatory | `/backend-engineering`, `/frontend-engineering` |
| VERIFICATION | mandatory | `/verification` + `verification-agent` |
| PRODUCTION_READINESS | mandatory | `/production-readiness` after a real verification log |
| COMPLETE | mandatory | Readiness criteria, or a human completion exemption |

```bash
python3 scripts/engineering/cli.py transition --project . --to <PHASE>
python3 scripts/engineering/cli.py transition --project . --to IMPLEMENTATION \
  --force --skip-reason "No high-risk component needs an LLD yet"
```

Do not jump `DISCOVERY` to `PRODUCTION_READINESS`. Do not enter implementation without an approved baseline.
Do not write `verificationEvidence.status = pass` unless the command ran and the log file exists.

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

After internal review and remediation (≤ `reviewPolicy.maxRemediationRounds`), write
`docs/engineering/architecture-approval-package.json` and present **one** package in the conversation:

- Recommendation and the architecture baseline
- Review results (who ran, findings, what is still open)
- Unresolved decisions and assumptions that need a person
- Risks, including anything marked `NOT VERIFIED`

Then ask the user to approve or reject that package. Wait for an explicit answer.

- Silence is not approval. A recommendation is not approval. A file you wrote is not consent.
- Do not reuse an earlier approval for a different baseline or decision.
- Do not type the attestation phrase yourself. Pass through the phrase the user supplied:

```bash
python3 scripts/engineering/cli.py approve-baseline --project . \
  --approver "<name the user gave>" \
  --attest "APPROVE BASELINE <version>"
```

Rejection:

```bash
python3 scripts/engineering/cli.py approve-baseline --project . \
  --decision reject --approver "<name the user gave>" \
  --attest "REJECT BASELINE <version>"
```

`--approver` is an attested display name. The CLI does not authenticate it. There is no `--yes`
and no environment variable that approves a baseline. If the command is interrupted, run it again
with the same approver; the journal completes the write without a second audit row.

Routine component LLDs afterward do not need another full approval when they validate against the frozen baseline.

## Review coordination

See `references/review-remediation.md`. Select reviewers from the design, not from a fixed list of every agent:

- `architecture-reviewer` for every architecture approval (cannot be exempted)
- `database-reviewer` when the baseline has data ownership or persistence, or the HLD/ADRs say so.
  `reviewScope.persistence: true` forces it. `false` does not hide a database in the design.
- `security-reviewer` when authentication or sensitive data is in the design or
  `reviewScope.authenticationOrSensitiveData` is true
- `performance-reviewer` when latency, throughput, or `reviewScope.performanceSensitive` is in scope

A reviewer who is not applicable needs no exemption. When a required reviewer is deliberately
skipped, the human attests. Do not type the phrase yourself:

```bash
python3 scripts/engineering/cli.py attest-review-exemption --project . \
  --reviewer security-reviewer --approver "<name the user gave>" \
  --reason "<why this review does not apply>" \
  --attest "EXEMPT REVIEWER security-reviewer FOR BASELINE <version>"
```

The command records the attested name, `identityAuthentication: not_performed`, the baseline
version, and the architecture-design fingerprint. Writing `status: exempt` into JSON is not enough.

After a reviewer agent returns, write `docs/engineering/reviews/<reviewer>.json` with `method`
`independent-reviewer-agent`, `evidenceFormat: 2`, `checklistCompleted: true`, `artifactsReviewed`
as `{path, sha256}` fingerprints, and `findingIds` (an empty array when there were none). Then set
`docs/engineering/architecture-review.json` to `evidenceFormat` 2. Compute hashes with
`package-approval` after the reports exist. Do not invent a hash for a file the reviewer did not
read, and do not refresh a stale hash to make validation pass. A v2.0.2 path-only report must be
re-reviewed. The CLI recomputes status. You must not mark the review `completed_eligible` because
you wrote a summary. An empty `findings.json` does not prove a review happened.

Store findings in `findings.json`: `findingId`, `reviewer`, `severity`, `evidence`, `affectedArtifact`,
`failureScenario`, `recommendation`, `remediationStatus`, `verificationEvidence`, `humanDecisionRequired`.
Accept a high finding only with `acceptance.acceptedBy`, `acceptedAt`, `reason`, and a matching row in
`approvals.md`. Critical findings must be remediated, not accepted.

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