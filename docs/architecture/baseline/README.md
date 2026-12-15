# Architecture baseline

Machine-readable contract shared by HLD, LLDs, API/DB artifacts, and ADRs. Markdown documents remain
the detailed human-readable sources; this baseline holds identifiers, boundaries, ownership, and
references — not a duplicate of every diagram.

## Files

| File | Purpose |
|---|---|
| `baseline.json` | Current approved baseline (`version`, `components`, `dataOwnership`, `interfaces`) |

When architecture is approved, increment `version` and set `project-state.json` →
`architectureBaselineVersion`. Downstream artifacts must declare the baseline version they implement.

### Versioning and approval policy

- Draft baselines use `0.x.y` while iterating; set a non-zero `version` (e.g. `1.0.0`) before approval.
- Approval is human attestation, not identity authentication. An offline CLI cannot prove who typed the command.
- The human must supply the exact phrase. Silence, a recommendation, a previous approval, and a generated record are not consent.
- There is no `--yes` flag and no environment variable that approves a baseline.

```bash
python3 scripts/engineering/cli.py approve-baseline --project . \
  --approver "<attested human name>" \
  --attest "APPROVE BASELINE 1.0.0"
```

Rejection uses `--decision reject --attest "REJECT BASELINE 1.0.0"`.

- The CLI records `approvedBy`, `approvedAt`, `approvalId`, and `approvalAttestation`.
  `identityAuthentication` is `not_performed`. `architectureSnapshotSha256` is the digest of the
  architecture that was reviewed. Approval metadata (`status`, `approvedAt`, `approvedBy`,
  `approvalId`, `approvalAttestation`) is excluded from that digest so the act of approving does
  not invalidate the review. Every other baseline field, including new design fields, is included.
- It rejects AI and automation names.
- Approval is refused from `DISCOVERY`, `REQUIREMENTS_DRAFT`, and an unreviewed `ARCHITECTURE_DRAFT`.
- A completed architecture review (`docs/engineering/architecture-review.json` plus reviewer report files) is required. An empty `findings.json` is not that review.
- Re-approving the same consistent version is idempotent. A new version needs a new review.
- The command writes `docs/engineering/approval-journal.json` first and then the baseline, project state, and `approvals.md`. If it is interrupted, run the same command again. It will not append a second audit row. If the journal or the files are malformed or disagree in a way the journal cannot explain, the command stops with an unrecoverable error and does not report success.

Validate:

```bash
python3 scripts/engineering/cli.py validate --project . --target baseline
```