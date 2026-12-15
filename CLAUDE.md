# {{PROJECT_NAME}}

<!-- template-only:start -->
> **You are in the ai-engineering-template repository itself.** This file is the *project-facing*
> CLAUDE.md that generated projects receive (placeholders are rendered and this block is removed).
> For maintaining the template, read `TEMPLATE_MAINTENANCE.md` and run
> `python3 scripts/template/template_tool.py verify` after every change.
<!-- template-only:end -->

Engineering principles, skills and reviewer agents come from the global layer (`~/.claude/`).
This file holds what is specific to **this** project. Keep it short (< ~100 lines) and factual.

## Project profile
- **Stack:** {{STACK}}
- **Created:** {{CREATED}} from ai-engineering-template (version in `.template-lock.json`)
- **Product docs:** `docs/product/` · **Architecture:** `docs/architecture/` (baseline in `baseline/`, ADRs in `adr/`) ·
  **Engineering state:** `docs/engineering/` · **Runbooks:** `docs/runbooks/` · **Templates:** `docs/templates/`

## Commands
| Purpose | Command |
|---|---|
| Fast checks (format, lint, unit, secret scan) | `scripts/verify.sh fast` |
| Full verification (build + all tests) | `scripts/verify.sh full` |
| Security checks | `scripts/verify.sh security` |
| Review DB migrations | `scripts/verify.sh migrations` |
| Hook self-tests | `python3 scripts/claude-hooks/tests/test_hooks.py` |
| Engineering state validate | `python3 scripts/engineering/cli.py validate --project .` |
| LLD vs baseline check | `python3 scripts/engineering/cli.py validate --project . --target lld` |
| Freeze architecture baseline | `python3 scripts/engineering/cli.py approve-baseline --project . --approver "<human>" --attest "APPROVE BASELINE <version>"` |
| Attest a reviewer exemption | `python3 scripts/engineering/cli.py attest-review-exemption --project . --reviewer <name> --approver "<human>" --reason "<why>" --attest "EXEMPT REVIEWER <name> FOR BASELINE <version>"` |
<!-- Add run/build/dev-server commands once the stack exists. -->

## Workflow for this project
- New capability: `/engineering-orchestrator` (coordinates discovery → architecture → implementation;
  state in `docs/engineering/`) → TDD (`/verification`) → reviewer agents → `scripts/verify.sh full`
  → evidence in the summary.
- Small change: failing test → fix → `scripts/verify.sh fast` → report evidence.
- Evidence lives in `.verification/` (git-ignored). Quote the verdict and log path.
- Quality gates are enforced by hooks in `.claude/settings.json` (see `scripts/claude-hooks/`):
  dangerous-command guard, secret scan on writes, per-file formatting, migration review,
  fast verification before `git commit`, and fast verification at the end of a turn when code changed
  (set `CLAUDE_STOP_VERIFY=off` to disable the latter for a session).

## Project-specific instructions
<!-- Domain summary, module layout, invariants that must never break (e.g. "never oversell a seat"),
     integration contracts, conventions that differ from the global defaults. Template sync never
     overwrites this file without approval. -->
