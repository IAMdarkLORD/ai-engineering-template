# Review remediation workflow

## Select reviewers

Applicability uses `reviewScope` when a flag is true, and still checks components, data ownership,
interfaces, constraints, the HLD, and ADRs. A false flag does not suppress a hit in that content.
Do not require every reviewer for every project. A reviewer the scope does not require needs no
exemption. A required reviewer is skipped only through `attest-review-exemption`.

| Trigger | Reviewers |
|---|---|
| Every architecture approval | architecture-reviewer (required; no exemption) |
| Data ownership, persistence, DDL, or `reviewScope.persistence` | database-reviewer |
| Auth, PII, payments, credentials, or `reviewScope.authenticationOrSensitiveData` | security-reviewer |
| Latency, throughput, hot paths, or `reviewScope.performanceSensitive` | performance-reviewer |

Write one report per completed reviewer at `docs/engineering/reviews/<reviewer>.json`:

```json
{
  "schemaVersion": 1,
  "evidenceFormat": 2,
  "reviewer": "architecture-reviewer",
  "status": "completed",
  "completedAt": "2026-12-15T12:00:00+00:00",
  "method": "independent-reviewer-agent",
  "checklistCompleted": true,
  "artifactsReviewed": [
    {"path": "docs/architecture/hld.md", "sha256": "<sha256 of the file bytes>"},
    {"path": "docs/architecture/baseline/baseline.json", "sha256": "<sha256 of the design projection>"}
  ],
  "findingIds": []
}
```

`method` must be `independent-reviewer-agent`. `evidenceFormat` must be 2. A summary field does not
complete the review. A path without `sha256` is not evidence. The baseline digest excludes
`status`, `approvedAt`, `approvedBy`, `approvalId`, and `approvalAttestation`. Recompute it from
the file. Do not copy a hash from an older report after the file changes.

Then write the package, which refuses to run until the review is eligible:

```bash
python3 scripts/engineering/cli.py package-approval --project . \
  --recommendation "Adopt the reviewed baseline."
```

Changing a reviewed file, the baseline design, a relevant ADR, findings, or decisions makes that
package stale. Set the baseline back to draft, bump `version`, re-run the affected reviewers, write
a new package, and ask for a new attestation. Do not reuse the previous approval.
Record the rollup in `docs/engineering/architecture-review.json` with status `not_started`,
`in_progress`, `completed_with_blockers`, or `completed_eligible`. The CLI recomputes that status
and rejects a rollup the reports do not support.

Provide: requirements digest, baseline version, relevant LLD excerpts, capacity assumptions.

## Finding lifecycle

1. Reviewer returns narrative — orchestrator normalizes into `findings.json`.
2. Deduplicate by `affectedArtifact` + root cause.
3. Prioritize: critical → high → medium → low.
4. Remediate AUTONOMOUS items (docs, diagrams, schema fixes) in the same session.
5. Record `verificationEvidence` after `verification-agent` or targeted checks.
6. Increment `remediationRound` in `project-state.json`; stop at `maxRemediationRounds` and escalate.

## Exit criteria (architecture approval)

- Review evidence status is `completed_eligible` (not an empty findings file).
- No open **critical** findings. Critical findings are remediated, not accepted away.
- **High** findings are remediated, or accepted on the finding (`acceptedBy`, `acceptedAt`, `reason`) and copied into `approvals.md`.
- Medium/low resolved, deferred with owner, or accepted.
- No unresolved `HUMAN_APPROVAL_REQUIRED` decisions or open assumptions that require human approval.
- No unresolved baseline contradictions (`validate --target baseline` and `--target all`).
- Missing evidence labelled `NOT VERIFIED` in the approval package — never implied pass.
- The human has replied with approval or rejection. Then run `approve-baseline` with their phrase.