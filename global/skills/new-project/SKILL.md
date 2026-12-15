---
name: new-project
description: Bootstrap a new software project from the user's ai-engineering-template — understand the idea, pick the technology profile and expected scale, create the project safely (local copy or GitHub template repository) without overwriting anything, configure project instructions and stack rules, draft the initial PRD and start architecture discovery, then validate the result. Use when the user says "new project", "start a project", "create an app", or runs /new-project.
argument-hint: "[project idea] [target directory]"
disable-model-invocation: true
---

# New Project Bootstrap

Creates a project from the engineering template and starts the engineering lifecycle.
**Never overwrite or delete existing directories. Never push, create remote repos, or deploy without
explicit approval.**

Template location: `$AI_ENGINEERING_TEMPLATE` (set in `~/.claude/settings.json` → `env`).
Tool: `${CLAUDE_SKILL_DIR}/scripts/template-tool.sh`.

Input from the user: $ARGUMENTS

## Workflow

### 1. Understand the idea (brief — full discovery comes later)
Ask in one batch only what you can't infer:
- What is the app, for whom, and the one outcome that matters?
- Application type: web app, API/backend service, mobile backend, data pipeline, CLI, library, platform.
- Preferred stack (default profile: Java 21 + Spring Boot + PostgreSQL backend; Next.js frontend).
- Expected scale at launch and in 12 months (users/DAU, data volume), and any compliance needs.
- Project name and parent directory (default `~/Desktop/Projects/<slug>` or as the user prefers).
- Local only, or also a GitHub repository (private by default)?

### 2. Choose the technology profile
Map to template stacks (comma-separate for multiple): `java-maven`, `node`, `python`, or `none`
(choose `none` when the stack isn't decided yet — architecture may decide it). Explain the choice in
one or two sentences; record it later as ADR-0001 if it's a real decision.

### 3. Check the target is free
`test -e "<dest>" && echo EXISTS` — if it exists, stop and ask for another path. Do not reuse,
merge into, or clean an existing directory.

### 4a. Create locally (default, recommended)
```
${CLAUDE_SKILL_DIR}/scripts/template-tool.sh init "<dest>" --name "<Name>" --stack <stacks>
```
This copies only project-facing files (no `.git`, no `global/`, `evals/`, or template tooling), renders
`CLAUDE.md`, activates `.github/workflows/ci-<stack>.yml`, writes `.template-lock.json`, and runs
`git init` (no commit). It refuses if `<dest>` exists (exit code 3).

### 4b. Or create on GitHub from the template repository (requires approval)
Recommended: create locally (4a), then — **after the user approves** — publish:
```
cd "<dest>" && git add -A && git commit -m "chore: bootstrap from ai-engineering-template"
gh repo create <owner>/<slug> --private --source . --remote origin   # no --push; push separately with approval
```
Alternative using GitHub's template feature (copies template-only files, which are then removed):
```
gh repo create <owner>/<slug> --private --template <owner>/ai-engineering-template --clone
${CLAUDE_SKILL_DIR}/scripts/template-tool.sh adopt <slug> --name "<Name>" --stack <stacks>        # dry run: shows removals
${CLAUDE_SKILL_DIR}/scripts/template-tool.sh adopt <slug> --name "<Name>" --stack <stacks> --yes  # after approval
```

### 5. Project-specific instructions
Edit the new project's `CLAUDE.md` "Project profile" and "Project-specific instructions" sections:
domain summary (3–5 lines), stack and versions, key commands, module layout, non-negotiable domain
rules (e.g. "never oversell"), and links to docs. Keep it under ~100 lines.

### 6. Technology rules and verification
- Stack rules under `.claude/rules/` are path-scoped and already present; remove clearly irrelevant
  ones only with the user's agreement.
- If the stack needs custom checks, create `.claude/verify.json` (see `scripts/verify.py` docstring).

### 7. Initial PRD
Inspect documents, manuals, requirements, and designs the user already supplied before asking anything.
Run `/product-discovery` with that material and write `docs/product/PRD.md` from `docs/templates/prd.md`.
Ask only for missing facts that would change scope, security, cost, or an irreversible decision.
Record reversible unknowns, including unknown NFR numbers, as explicit assumptions with a range and continue.
Do not add a separate confirmation gate for scope or NFR numbers. Those are not the architecture approval.
Consequential `HUMAN_APPROVAL_REQUIRED` items travel into the orchestrator's single approval package.

### 8. Begin engineering lifecycle
Run `/engineering-orchestrator` so `docs/engineering/project-state.json` tracks phase and next actions.
For non-trivial products it delegates to `/product-discovery` and `/system-architecture` (consolidated
approval package instead of multiple chat gates). For small tools, a short ADR plus baseline stub is enough.

### 9. Validate
```
${CLAUDE_SKILL_DIR}/scripts/template-tool.sh verify --project "<dest>"
cd "<dest>" && scripts/verify.sh fast
```
Report the actual output. `NOT VERIFIED` from verify.sh is expected until code exists.

## Deliverables
New project directory, rendered `CLAUDE.md`, `.template-lock.json`, `docs/product/PRD.md` (draft),
initial architecture notes or ADR, validation output.

## Quality checklist
- [ ] Destination did not exist before; nothing outside it was modified.
- [ ] No `.git` from the template, no template-only files, no secrets copied.
- [ ] CLAUDE.md filled with real project facts; no `{{PLACEHOLDER}}` left.
- [ ] Stack workflow present only for chosen stacks.
- [ ] PRD draft with explicit assumptions; the user was asked only where information was missing and material.
- [ ] `template_tool.py verify --project` PASSED (output shown).
- [ ] No commit/push/remote creation without approval.
