# Changelog

All notable changes to the ai-engineering-template. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [SemVer](https://semver.org/) — MAJOR for breaking changes to project layout/hook contracts,
MINOR for new capabilities, PATCH for fixes and wording.

## [Unreleased]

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
