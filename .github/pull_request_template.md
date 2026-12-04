## What and why
<!-- Link the issue / PRD / ADR. -->

## Verification evidence
<!-- Paste the summary from `scripts/verify.sh full` (and link the CI run). Mark anything not verified. -->
```
VERIFICATION (full) — …
```
- [ ] Tests added/updated for each changed behaviour (no tests skipped or weakened)
- [ ] NOT VERIFIED items listed with reasons

## Risk review
- [ ] DB migrations reviewed (backward compatible; `scripts/verify.sh migrations`)
- [ ] Security-sensitive change reviewed (authn/authz, input, secrets, PII)
- [ ] Performance-sensitive change measured or justified
- [ ] Docs/diagrams/ADRs updated

## Rollout and rollback
<!-- Feature flags, migration order, how to roll back. -->
