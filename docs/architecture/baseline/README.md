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

Validate:

```bash
python3 scripts/engineering/cli.py validate --project . --target baseline
```