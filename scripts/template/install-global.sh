#!/usr/bin/env bash
# Install / update the global Claude Code layer (~/.claude) from this repository's global/ directory.
#
#   scripts/template/install-global.sh            # dry run: show what would change (default)
#   scripts/template/install-global.sh --apply    # back up then install
#
# Safety:
#   * Only touches ~/.claude/CLAUDE.md, ~/.claude/skills/<our skills>/, ~/.claude/agents/<our agents>.md.
#   * Never modifies ~/.claude/settings.json (edit settings deliberately; see README).
#   * Before any change, copies every file it will replace into ~/.claude/backups/ai-eng-<timestamp>/.
#   * Leaves unrelated skills/agents untouched; never deletes anything outside the backup copy.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC="$REPO/global"
DEST="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1

[[ -d "$SRC" ]] || { echo "error: $SRC not found" >&2; exit 1; }
mkdir -p "$DEST"

changes=0
backup="$DEST/backups/ai-eng-$(date -u +%Y%m%dT%H%M%SZ)"

while IFS= read -r -d '' file; do
  rel="${file#"$SRC"/}"
  target="$DEST/$rel"
  if [[ -f "$target" ]] && cmp -s "$file" "$target"; then
    continue
  fi
  changes=$((changes + 1))
  if [[ -f "$target" ]]; then state="UPDATE"; else state="ADD"; fi
  echo "$state  ~/.claude/$rel"
  if [[ $APPLY -eq 1 ]]; then
    if [[ -f "$target" ]]; then
      mkdir -p "$backup/$(dirname "$rel")"
      cp -p "$target" "$backup/$rel"
    fi
    mkdir -p "$(dirname "$target")"
    cp -p "$file" "$target"
  fi
done < <(find "$SRC" -type f ! -name '.DS_Store' -print0 | sort -z)

# Report files in our managed skill/agent folders that no longer exist in the source (never auto-deleted).
for skill in "$SRC"/skills/*/; do
  name="$(basename "$skill")"
  [[ -d "$DEST/skills/$name" ]] || continue
  while IFS= read -r -d '' f; do
    rel="${f#"$DEST"/}"
    [[ -e "$SRC/$rel" ]] || echo "STALE ~/.claude/$rel (not in source; remove manually if intended)"
  done < <(find "$DEST/skills/$name" -type f ! -name '.DS_Store' -print0)
done

if [[ $changes -eq 0 ]]; then
  echo "Global layer is up to date ($DEST)."
elif [[ $APPLY -eq 1 ]]; then
  echo "Installed $changes file(s) into $DEST."
  [[ -d "$backup" ]] && echo "Backups of replaced files: $backup"
  echo "Start a new Claude Code session (or run /reload-skills) to pick up changes."
else
  echo "Dry run: $changes file(s) would change. Re-run with --apply to install."
fi
