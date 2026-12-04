#!/usr/bin/env python3
"""PreToolUse(Write|Edit|MultiEdit) guard: refuse to write secrets or edit secret files.

Reports only the pattern name and line number — never the matched value.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
from common import find_secrets, is_secret_file, pre_tool_decision, read_event, written_texts  # noqa: E402


def main() -> int:
    event = read_event()
    tool_input = event.get("tool_input") or {}
    path = tool_input.get("file_path") or ""

    if path and is_secret_file(path):
        pre_tool_decision(
            "ask",
            f"[scan_secrets] {Path(path).name} looks like a secrets file. Claude should not write real "
            "credentials; use a *.example file with placeholders. Approve only if this is intentional.",
        )

    findings: list[tuple[int, str]] = []
    for text in written_texts(tool_input):
        findings.extend(find_secrets(text))
    if findings:
        detail = ", ".join(f"line {n}: {name}" for n, name in findings[:5])
        pre_tool_decision(
            "deny",
            f"[scan_secrets] Possible secret in content for {path or 'file'} ({detail}). Use an environment "
            "variable or secret-manager reference instead. If this is a false positive, add the comment "
            "'secret-scan: allow' with a justification on that line.",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
