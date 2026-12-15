# ai-engineering-template

A reusable **AI software engineering environment** for Claude Code: global engineering skills and
reviewer agents, plus a project template with quality-gate hooks, verification tooling, documentation
templates, CI starters and an evaluation framework.

Goal: make Claude behave like a disciplined, evidence-driven engineering team — requirements and
numbers before technology, tests before claims, approval before risk.

## Two layers

| Layer | Location | Contents | How it gets there |
|---|---|---|---|
| **A. Global (personal)** | `~/.claude/` | `CLAUDE.md`, 11 skills, 5 agents, experience library, personal settings | `scripts/template/install-global.sh --apply` from `global/` |
| **B. Project template** | this repo | Project `CLAUDE.md`, `.claude/settings.json` + rules, hooks, `scripts/verify.sh`, docs templates, CI templates | `/new-project` or `template_tool.py init` |

Global skills/agents are **not** copied into projects; projects only carry project-specific configuration.

## Quick start

```bash
# 1. Point Claude Code at this template (already set in ~/.claude/settings.json → env):
#    "AI_ENGINEERING_TEMPLATE": "<path to this repo>"

# 2. Install/refresh the global layer (dry run first)
scripts/template/install-global.sh
scripts/template/install-global.sh --apply

# 3. Create a project (inside Claude Code)
/new-project a ticket booking platform for concerts, Java + Next.js

#    …or directly from a shell
python3 scripts/template/template_tool.py init ~/Desktop/Projects/ticketing \
  --name "Ticketing" --stack java-maven,node

# 4. Inside the new project
scripts/verify.sh fast
```

## Skills (global, invoke with `/name`)
| Skill | Use for |
|---|---|
| `/engineering-orchestrator` | **Lifecycle entry:** state-aware coordination from discovery through production readiness |
| `/engineering-experience` | Retrieve curated engineering patterns by topic (feeds, payments, DB, cache, …) |
| `/product-discovery` | Idea → PRD, FR/NFR, journeys, stories, acceptance criteria, MVP cut |
| `/system-architecture` | Capacity maths, alternatives, HLD/LLD, C4/sequence/ER/deployment diagrams, failure analysis, ADRs |
| `/backend-engineering` | Java/Spring Boot (default) and other backends: APIs, data, transactions, idempotency, concurrency |
| `/frontend-engineering` | React/Next.js: states, accessibility, performance, security, Playwright journeys |
| `/verification` | TDD and test strategy; evidence protocol |
| `/performance-engineering` | Targets, k6 load/stress/spike/soak tests, bottleneck analysis, capacity planning |
| `/production-readiness` | Docker, Terraform, CI/CD, secrets, observability, SLOs, DR, releases |
| `/new-project` | Bootstrap a project from this template (user-invoked only) |
| `/sync-engineering-template` | Three-way compare a project with the template and apply approved updates (user-invoked only) |

## Agents (global)
`architecture-reviewer`, `database-reviewer`, `security-reviewer` (read-only tools) ·
`performance-reviewer` (read-only + Bash for calculations) · `verification-agent` (runs checks, may not edit).
Ask e.g. "Use the database-reviewer agent on the new migration".

## Quality gates (project hooks — `.claude/settings.json`)
| Event | Script | What it does | Cost |
|---|---|---|---|
| PreToolUse `Bash` | `guard_bash.py` | Denies catastrophic commands; asks before push/deploy/destructive DB/infra ops | ~50 ms |
| PreToolUse `Bash` `if: git commit` | `pre_commit_gate.py` | Staged secret scan + `verify.sh fast`; blocks commit on failure | only on commit |
| PreToolUse `Write\|Edit` | `scan_secrets.py` | Blocks writing secrets; asks before writing secret files | ~50 ms |
| PostToolUse `Write\|Edit` | `format_file.py` | Formats only the changed file (prettier/ruff/gofmt/terraform) if installed | per edit |
| PostToolUse `Write\|Edit` | `check_migration.py` | Flags destructive/locking SQL, bad Flyway names, edits to committed migrations | only migrations |
| Stop | `stop_verify.py` | If code changed since last green run, runs `verify.sh fast`; blocks "done" on failure | only when changed |

`scripts/verify.sh fast|full|security|migrations` is the single entry point used by hooks, agents and
CI (`--strict` in CI so missing tools fail). Evidence: `.verification/*.log`, `latest.json`, `history.jsonl`.

## Engineering state (per project)
Persistent progress lives in `docs/engineering/` (`project-state.json`, decisions, assumptions,
artifact dependencies, review findings) and `docs/architecture/baseline/baseline.json`. Resume with
`/engineering-orchestrator` — not chat memory.

```bash
python3 scripts/engineering/cli.py validate --project .          # includes every discovered LLD
python3 scripts/engineering/cli.py validate --project . --target lld
python3 scripts/engineering/cli.py package-approval --project . \
  --recommendation "Adopt the reviewed baseline."
python3 scripts/engineering/cli.py approve-baseline --project . \
  --approver "<attested human name>" --attest "APPROVE BASELINE 1.0.0"
python3 scripts/engineering/cli.py attest-review-exemption --project . \
  --reviewer security-reviewer --approver "<attested human name>" \
  --reason "This slice has no authentication or sensitive data." \
  --attest "EXEMPT REVIEWER security-reviewer FOR BASELINE 1.0.0"
python3 scripts/engineering/cli.py transition --project . --to IMPLEMENTATION \
  --force --skip-reason "No high-risk component needs an LLD yet"
python3 scripts/engineering/cli.py impact --project . --artifact HLD --upstream PRD --dry-run
```

`validate --target all` checks discovered LLDs and does not require an LLD before component design.
`impact` exits non-zero when the graph is invalid. `--dry-run` does not change `change-impact.md`.
`--force` skips only inactive conditional phases (`HUMAN_DECISION_REQUIRED` when nothing is waiting,
`COMPONENT_DESIGN` when the risk profile does not require it) and needs `--skip-reason`.
Baseline approval records attestation, not authenticated identity. The CLI will not treat silence,
a recommendation, or `--yes` as consent. Reviewer reports store SHA-256 fingerprints of the files
they reviewed. Changing those files makes the review and the approval package stale.
`validate --target all` rejects a later lifecycle phase that claims approval without that current
evidence, including after a hand edit of `project-state.json`. An interrupted approval is resumed
from `approval-journal.json` only when the architecture snapshot is unchanged.

## Template versioning and sync
- `TEMPLATE_VERSION` (SemVer) + `CHANGELOG.md`; each project records its version and per-file hashes
  in `.template-lock.json`.
- In a project run `/sync-engineering-template`, or:
  ```bash
  T=$AI_ENGINEERING_TEMPLATE/scripts/template/template_tool.py
  python3 $T status --project .            # template-updated / project-modified / conflict / new / removed
  python3 $T diff   --project . <file>     # review
  python3 $T apply  --project . <file>...  # only approved files; backups in .template-sync-backup/
  python3 $T accept --project . <file>...  # keep project version, mark reviewed
  ```

## Publishing as a GitHub Template Repository
`gh` must be authenticated first (`gh auth login`). Then, with your approval at each step:
```bash
git push -u origin main                                   # remote: github.com/IAMdarkLORD/ai-engineering-template
gh repo edit IAMdarkLORD/ai-engineering-template --template   # mark as a template repository
# or: GitHub → Settings → General → "Template repository"
```
Create a project from the GitHub template:
```bash
gh repo create <owner>/<name> --private --template IAMdarkLORD/ai-engineering-template --clone
python3 $AI_ENGINEERING_TEMPLATE/scripts/template/template_tool.py adopt <name> --name "<Name>" --stack java-maven         # dry run
python3 $AI_ENGINEERING_TEMPLATE/scripts/template/template_tool.py adopt <name> --name "<Name>" --stack java-maven --yes   # apply
```
Recommended alternative: `init` locally, then `gh repo create <owner>/<name> --private --source . --remote origin`.

## Evaluations
`evals/` contains architecture, implementation, and security suites, plus **workflow evals**
(orchestration, state recovery, impact analysis). Listing a scenario does not mean such a system has been
built or validated. See `evals/README.md` and `evals/workflow-evals/README.md`.

## Maintenance
See `TEMPLATE_MAINTENANCE.md`. Always run:
```bash
python3 scripts/claude-hooks/tests/test_hooks.py
python3 scripts/template/template_tool.py verify
```

## Requirements
macOS/Linux, Python 3.9+, git. Optional per stack: JDK 21 + Maven, Node 22, Docker (Testcontainers),
k6, Terraform, ruff, gitleaks. Missing tools are reported as `SKIPPED`/`NOT VERIFIED`, never as passing.
