# Changelog

All notable changes to the ai-engineering-template. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [SemVer](https://semver.org/) — MAJOR for breaking changes to project layout/hook contracts,
MINOR for new capabilities, PATCH for fixes and wording.

## [Unreleased]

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
