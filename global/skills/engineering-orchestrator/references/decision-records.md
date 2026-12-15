# Decision and assumption JSON records

ADRs in `docs/architecture/adr/` remain the human-readable record. Mirror significant decisions in
`docs/engineering/decisions.json` for machine traceability.

## Decision object (append to `decisions` array)

- `decisionId`: `DEC-<n>`
- `context`, `problem`
- `requirementsAffected`: `["FR-1"]`
- `optionsConsidered`: `[{ "name", "pros", "cons" }]`
- `recommendedOption`
- `rationale`
- `authority`: `AUTONOMOUS` | `RECOMMENDATION` | `HUMAN_APPROVAL_REQUIRED`
- `status`: `proposed` | `accepted` | `rejected` | `deferred` | `superseded`
- `adrPath`: optional link `docs/architecture/adr/NNNN-title.md`
- `affectedArtifacts`: artifact IDs
- `approvalHistory`: `[{ "at", "approver", "notes" }]`
- `revisitCondition`

## Assumption object

- `assumptionId`: `ASM-<n>`
- `description`, `valueOrRange`, `source`, `confidence`
- `impactIfWrong`, `reversibility`
- `owner`, `affectedArtifacts`
- `status`: `open` | `verified` | `rejected` | `superseded`
- `humanApprovalRequired`: boolean

When an ADR is **Accepted**, update matching `decisionId` and remove from `outstandingHumanDecisions`.
Do not reopen accepted decisions without new evidence recorded as a new decision superseding the old.