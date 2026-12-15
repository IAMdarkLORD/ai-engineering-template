# Review remediation workflow

## Select reviewers

| Trigger | Reviewers |
|---|---|
| HLD / baseline | architecture-reviewer (+ security, performance as needed) |
| DDL / migrations | database-reviewer |
| Auth / PII / uploads | security-reviewer |
| NFR numbers / hot paths | performance-reviewer |

Provide: requirements digest, baseline version, relevant LLD excerpts, capacity assumptions.

## Finding lifecycle

1. Reviewer returns narrative — orchestrator normalizes into `findings.json`.
2. Deduplicate by `affectedArtifact` + root cause.
3. Prioritize: critical → high → medium → low.
4. Remediate AUTONOMOUS items (docs, diagrams, schema fixes) in the same session.
5. Record `verificationEvidence` after `verification-agent` or targeted checks.
6. Increment `remediationRound` in `project-state.json`; stop at `maxRemediationRounds` and escalate.

## Exit criteria (architecture approval)

- No open **critical** findings.
- **High** resolved, or accepted in `approvals.md` with authorized human.
- Medium/low resolved, deferred with owner, or accepted.
- No unresolved baseline contradictions (`validate --target baseline`).
- Missing evidence labelled `NOT VERIFIED` in the approval package — never implied pass.