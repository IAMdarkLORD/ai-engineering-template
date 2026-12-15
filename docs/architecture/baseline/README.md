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
- Human approval **only** via:
  `python3 scripts/engineering/cli.py approve-baseline --project . --approver "<human>"`
- The CLI records `approvedBy`, `approvedAt`, and `approvalId`; it **rejects** AI/automated approver names.
- Re-approving the same version is idempotent; changing an approved baseline requires a **new** `version` bump and review.

Validate:

```bash
python3 scripts/engineering/cli.py validate --project . --target baseline
```