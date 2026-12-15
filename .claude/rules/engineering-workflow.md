# Engineering workflow rules (always loaded)

- Scale the process to the change (see global CLAUDE.md). Small fixes: test → fix → verify. New
  capabilities: plan → TDD → `scripts/verify.sh full` → reviewer agent for risky areas.
- Architecture-affecting decisions get an ADR in `docs/architecture/adr/` (template:
  `docs/templates/adr.md`) and traceability in `docs/engineering/decisions.json`. Use
  `/engineering-orchestrator` for the one architecture approval package. Do not add a second
  scope or NFR confirmation after discovery. Ask only for missing facts that change the result;
  record reversible unknowns as assumptions. Escalate `HUMAN_APPROVAL_REQUIRED` items inside
  that package. Silence is not approval.
- Reviewer reports must record SHA-256 fingerprints of the files reviewed. Do not mark a review
  complete, invent a hash, or exempt a reviewer by editing JSON. Exemptions go through
  `attest-review-exemption`. A changed HLD or baseline design makes the old approval stale.
- Keep docs and diagrams in sync with code in the same change. Stale docs are bugs.
- Evidence: cite `scripts/verify.sh` output and the `.verification/` log path. Missing tools are
  `NOT VERIFIED`, never PASS.
- Never commit, push, deploy, delete, or run destructive DB/infra commands without approval.
- Don't edit `.template-lock.json` by hand; use `/sync-engineering-template`.
