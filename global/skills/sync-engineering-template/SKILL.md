---
name: sync-engineering-template
description: Compare a project created from the ai-engineering-template with the current template version, show differences, classify safe updates vs project customisations vs conflicts, and apply only the updates the user approves — preserving project-specific instructions. Use when the user runs /sync-engineering-template, asks to update a project's engineering config/hooks/rules/docs templates, or asks which template version a project uses.
argument-hint: "[project directory, default: current]"
disable-model-invocation: true
---

# Template Synchronisation

Brings template improvements into an existing project **without ever overwriting project changes
blindly.** Every file change requires the user's approval.

Tool: `${CLAUDE_SKILL_DIR}/scripts/template-tool.sh` with `--project <dir>`
(default project: the current working directory). Target: $ARGUMENTS

## How it works
`.template-lock.json` records, for every template-managed file, the hash of the version the project
last received. Comparing **project file ⇄ lock ⇄ current template** gives a three-way classification:

| State | Meaning | Default action |
|---|---|---|
| `template-updated` | Template changed; project file untouched since last sync | Propose apply |
| `new-in-template` | New file in the template | Propose apply |
| `project-modified` | Project customised it; template unchanged | Keep — nothing to do |
| `conflict` | Both changed | Show diff; user decides: merge by hand, take template, or keep project (`accept`) |
| `removed-in-template` | Template no longer ships it | Ask; delete only with approval (`--allow-delete`) |
| `deleted-in-project` | Project removed it deliberately | Keep deleted |

## Workflow
1. **Identify versions.** Run `status`; report project's template version/commit vs current template
   version and the CHANGELOG entries in between.
   ```
   ${CLAUDE_SKILL_DIR}/scripts/template-tool.sh status --project .
   ```
2. **Show differences.** For each `template-updated`, `new-in-template`, `conflict` and
   `removed-in-template` file, run `diff` and summarise what changed and why it matters (use the
   CHANGELOG). Group by area: hooks/scripts, settings, rules, docs templates, CI.
   ```
   ${CLAUDE_SKILL_DIR}/scripts/template-tool.sh diff --project . <file>...
   ```
3. **Special care:**
   - `CLAUDE.md` and `.claude/settings.json` usually contain project customisations. For conflicts,
     propose a **manual merge** (Edit the project file to include the template's new lines while
     keeping project content), then `accept` the file.
   - Never replace project-specific instructions, permissions or hooks without explicit approval.
   - Hook/script updates: after applying, run `python3 scripts/claude-hooks/tests/test_hooks.py`.
4. **Propose a selective update plan:** table of file → state → recommendation (apply / merge / keep /
   delete) → reason. **Ask for approval** (the user may approve a subset).
5. **Apply only approved files:**
   ```
   ${CLAUDE_SKILL_DIR}/scripts/template-tool.sh apply --project . <approved files>
   ${CLAUDE_SKILL_DIR}/scripts/template-tool.sh accept --project . <files kept or merged by hand>
   ```
   Backups of replaced files go to `.template-sync-backup/<timestamp>/` (git-ignored).
6. **Validate:** `template_tool.py verify --project .`, hook tests, and `scripts/verify.sh fast`.
   Show the output. Run `status` again — remaining pending items are listed.
7. **Summarise** what changed, what was kept, backups location, and suggest a commit message.
   Do not commit unless asked.

## Rules
- Never run `apply` on files the user has not approved. Never use `--allow-conflict` or
  `--allow-delete` without explicit approval for those files.
- Never edit `.template-lock.json` by hand.
- If the project has no lock file, it wasn't created from the template: offer a manual comparison
  (`diff -ru` of selected files) instead, read-only.

## Quality checklist
- [ ] Versions and CHANGELOG range reported.
- [ ] Every proposed change shown as a diff or summarised from one.
- [ ] Project-specific content preserved; conflicts resolved explicitly.
- [ ] Only approved files changed; backups exist.
- [ ] Verification and hook tests run after applying; results shown.
