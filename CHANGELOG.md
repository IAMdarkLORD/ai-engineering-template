# Changelog

All notable changes to the ai-engineering-template. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [SemVer](https://semver.org/) — MAJOR for breaking changes to project layout/hook contracts,
MINOR for new capabilities, PATCH for fixes and wording.

## [Unreleased]

## [2.0.3] - 2026-12-15
### Added
- Content-addressed reviewer evidence (`evidenceFormat` 2). Each reviewed artifact stores a SHA-256.
  `baseline.json` is hashed from its architecture-design projection, so approval metadata does not
  invalidate the review. The approval package records `architectureSnapshotSha256` for the HLD,
  baseline design, reviewed architecture artifacts, ADRs and deployment documents when present,
  findings, decisions, assumptions, reviewer reports, and the review record. The package does not
  hash itself, `approvals.md`, or the approval journal.
- `attest-review-exemption` records an explicit phrase, attested name, baseline version, and
  architecture-design fingerprint in `review-exemptions.json` and `approvals.md`.
  `identityAuthentication` is `not_performed`. The architecture reviewer cannot be exempted.
- `package-approval` writes an approval package from the current snapshot and refuses to do so
  until the review evidence is eligible. It does not rewrite reviewer reports.
- `validate --target all` rejects later lifecycle phases (`ARCHITECTURE_APPROVED` through `COMPLETE`)
  when review evidence, the approval snapshot, or the audit row is missing, stale, or inconsistent,
  including when `project-state.json` was edited by hand.

### Changed
- v2.0.2 reviewer reports that only list paths are not valid evidence. Re-run the reviewers and
  regenerate the approval package. Do not invent hashes.
- A reviewer exemption written only into `architecture-review.json` is rejected.
- An approval journal stores the architecture snapshot digest. Recovery refuses a changed snapshot
  instead of approving it. A changed architecture needs a new baseline version and a new attestation.

## [2.0.2] - 2026-12-15
### Added
- Architecture review record (`docs/engineering/architecture-review.json`) and per-reviewer JSON reports.
  Empty findings or a generated summary do not count as a completed review. Applicable reviewers follow
  persistence, sensitive-data, and performance scope, with documented exemptions.
- Explicit baseline attestation phrase (`--attest "APPROVE BASELINE <version>"` or `REJECT BASELINE <version>`).
  `--approver` is recorded as human attestation, not authenticated identity. No `--yes` or environment bypass.
- Recoverable approval journal so an interrupted `approve-baseline` can be retried without duplicate audit rows.
- Path-aware lifecycle transitions. `--force` skips only inactive conditional phases and requires `--skip-reason`.
- `validate --target all` checks every discovered LLD. `impact` returns non-zero for unknown ids, cycles, and broken dependencies, and `--dry-run` does not modify `change-impact.md`.
- Engineering unit tests in `.github/workflows/template-ci.yml`, including feature-branch pushes.

### Changed
- `new-project` no longer asks for a separate scope and NFR confirmation before the orchestrator.
  Missing reversible facts are assumptions. The orchestrator still owns the architecture approval package.
- Lifecycle evidence for architecture approval, implementation, production readiness, and completion is enforced by the CLI. Missing verification output is not a pass.

## [2.0.1] - 2026-12-15
### Added
- `validate --target lld`: JSON frontmatter validation against `baseline.json` (componentId, ownership, version).
- `approve-baseline`: human-only baseline freeze with prerequisite checks and idempotent re-approval.
- Lifecycle transition preconditions (`IMPLEMENTATION`, `ARCHITECTURE_APPROVED`, `COMPLETE`); `--force` cannot bypass them.
- Dependency impact rewrite with per-edge version comparison, transitive reporting, cycle detection, `--dry-run`.
- Experience index `evidenceClass` validation and stricter index checks.

### Changed
- `product-discovery`, `system-architecture`, orchestrator: single lifecycle authority; removed competing approval gates when orchestrated.
- WF-03 fixture enforced via production `validate_lld`.

### Fixed
- Impact analysis no longer compares unrelated artifact versions when walking the graph.

## [2.0.0] - 2026-12-15
### Added
- **Engineering orchestrator** (`global/skills/engineering-orchestrator/`): lifecycle entry point with
  persistent state, decision authority, consolidated architecture approval, review coordination.
- **Engineering experience** (`global/skills/engineering-experience/`, `global/experience/`): curated
  patterns with `validationStatus` and tag-based retrieval CLI.
- **Project engineering state** (`docs/engineering/`, `scripts/engineering/cli.py`): project-state,
  decisions, assumptions, artifact dependencies, findings, validators, lifecycle transitions, impact
  analysis.
- **Architecture baseline** (`docs/architecture/baseline/`): machine-readable contract for HLD/LLD consistency.
- **Workflow evaluations** (`evals/workflow-evals/`): 12 orchestration scenarios + deterministic fixture tests.
- Template `init` scaffolds engineering directories; `template_tool.py verify` runs engineering tests and
  optional project state validation.

### Changed
- `/system-architecture` integrates baseline and points to orchestrator for approval packaging.
- Global and project `CLAUDE.md` / engineering-workflow rules reference `/engineering-orchestrator`.
- Global skill count expectation in verify: ≥11 skills.

## [1.0.0] - 2026-12-04
### Added
- Global layer source (`global/`): CLAUDE.md, 9 skills (product-discovery, system-architecture,
  backend-engineering, frontend-engineering, verification, performance-engineering,
  production-readiness, new-project, sync-engineering-template) and 5 agents (architecture-, database-,
  security-, performance-reviewer, verification-agent); `scripts/template/install-global.sh`.
- Project configuration: `.claude/settings.json` (least-privilege permissions + hooks), path-scoped
  rules in `.claude/rules/`.
- Hooks (`scripts/claude-hooks/`): guard_bash, scan_secrets, format_file, check_migration,
  pre_commit_gate, stop_verify; unit tests.
- `scripts/verify.sh` verification entry point with evidence logs and `--strict` CI mode.
- 14 documentation templates in `docs/templates/`; reference index `docs/reference-index.md`.
- Evaluation framework: 5 architecture scenarios + rubric, 2 implementation evals, 2 security evals.
- Stack CI workflow templates (java-maven, node, python) pinned to action commit SHAs; template self-CI.
- `scripts/template/template_tool.py`: init, adopt, status, diff, apply, accept, verify.
