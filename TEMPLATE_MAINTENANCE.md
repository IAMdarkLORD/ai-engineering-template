# Maintaining the ai-engineering-template

The template is a maintained product. Changes flow: edit here → verify → bump version → commit →
(optionally) publish → install global layer → sync projects selectively.

## Layout
| Path | Purpose | Copied to projects? |
|---|---|---|
| `global/` | Source of truth for `~/.claude` (CLAUDE.md, skills, agents, `experience/`) | No — installed with `install-global.sh` |
| `.claude/settings.json`, `.claude/rules/` | Project permissions, hooks, path-scoped rules | Yes |
| `scripts/claude-hooks/`, `scripts/verify.*` | Quality gates and verification entry point | Yes |
| `docs/templates/`, `docs/reference-index.md` | Documentation templates and source index | Yes |
| `.github/workflow-templates/` | Stack CI (activated per stack as `ci-<stack>.yml`) | Yes |
| `scaffold/` | Project README/CHANGELOG (rendered into project root) | Yes (mapped) |
| `evals/` | Capability evaluations | No |
| `scripts/template/` | Template tooling | No |
| `CLAUDE.md` | Project-facing instructions; `template-only` block stripped on init | Yes (rendered) |

Exclusions are listed in `.template-exclude`. Placeholders: `{{PROJECT_NAME}}`, `{{PROJECT_SLUG}}`,
`{{STACK}}`, `{{CREATED}}`.

## Change procedure
1. Edit files. Keep skills < 500 lines; move detail into `references/`.
2. Verify:
   ```
   python3 scripts/claude-hooks/tests/test_hooks.py
   python3 scripts/template/template_tool.py verify
   ```
3. Smoke-test generation in a scratch location (never inside this repo):
   ```
   python3 scripts/template/template_tool.py init /tmp/tpl-smoke-$$ --name "Smoke" --stack java-maven
   python3 scripts/template/template_tool.py verify --project /tmp/tpl-smoke-$$
   ```
4. Bump `TEMPLATE_VERSION` (SemVer) and add a `CHANGELOG.md` entry. `verify` fails if they disagree.
5. Commit. Push only when you choose to.
6. Global layer: `scripts/template/install-global.sh` (dry run) → `--apply`.
7. Projects: run `/sync-engineering-template` inside each project to review and selectively apply.

## Versioning rules
- MAJOR: hook contract changes, renamed/moved project paths, settings structure changes requiring manual migration.
- MINOR: new rules, templates, hooks, skills, agents, stacks.
- PATCH: fixes, wording, pattern tuning.

## Upgrading Claude Code conventions
When Claude Code changes skill/agent/hook formats, check the official docs first, update `global/` and
`.claude/settings.json`, extend `template_tool.py verify` to check the new rule, and note it in the CHANGELOG.
