#!/usr/bin/env bash
# Thin wrapper so skills can call the template tool via a literal path (no shell-variable expansion
# in the command line, which Claude Code's permission checks treat as needing approval).
# The template location comes from AI_ENGINEERING_TEMPLATE (set in ~/.claude/settings.json → env).
set -euo pipefail
T="${AI_ENGINEERING_TEMPLATE:-}"
if [[ -z "$T" || ! -f "$T/scripts/template/template_tool.py" ]]; then
  echo "error: AI_ENGINEERING_TEMPLATE is not set to an ai-engineering-template checkout." >&2
  echo "Set it in ~/.claude/settings.json under \"env\"." >&2
  exit 2
fi
exec python3 "$T/scripts/template/template_tool.py" "$@"
