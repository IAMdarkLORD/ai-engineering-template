#!/usr/bin/env python3
"""PreToolUse(Bash) gate for `git commit`: run fast verification and a staged-content secret scan.

Configured with `"if": "Bash(git commit *)"` so it only starts for commits; it also re-checks the
command itself so it stays cheap if the `if` filter is unavailable.
Denies the commit when checks fail, quoting the evidence log path.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
from common import find_secrets, is_secret_file, pre_tool_decision, project_dir, read_event  # noqa: E402

COMMIT_RE = re.compile(r"(^|[;&|(]\s*|\s)git\s+(-C\s+\S+\s+)?commit\b")


def staged_secret_findings(root: Path) -> list[str]:
    try:
        names = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"], cwd=root,
                               capture_output=True, text=True, timeout=20).stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        return []
    findings = []
    for rel in names:
        if is_secret_file(rel):
            findings.append(f"{rel}: secrets file staged")
            continue
        try:
            blob = subprocess.run(["git", "show", f":{rel}"], cwd=root, capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError):
            continue
        findings += [f"{rel}:{n}: {name}" for n, name in find_secrets(blob)]
    return findings


def main() -> int:
    event = read_event()
    command = (event.get("tool_input") or {}).get("command") or ""
    if not COMMIT_RE.search(command):
        return 0
    root = project_dir(event)

    secrets = staged_secret_findings(root)
    if secrets:
        pre_tool_decision("deny", "[pre_commit_gate] Staged content looks like it contains secrets: "
                          + "; ".join(secrets[:5]) + ". Unstage it and use a secret manager / env var.")

    verify = root / "scripts" / "verify.sh"
    if not verify.exists():
        return 0
    try:
        proc = subprocess.run([str(verify), "fast", "--quiet"], cwd=root, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        pre_tool_decision("deny", "[pre_commit_gate] fast verification timed out (>900s). Investigate before committing.")
    out = (proc.stdout or "")[-3000:]
    if proc.returncode != 0:
        pre_tool_decision(
            "deny",
            "[pre_commit_gate] Fast verification FAILED — commit blocked. Fix the failures (do not weaken tests) "
            "or ask the user to override.\n" + out,
        )
    # Passing: let the normal permission flow continue (no explicit allow). Surface the summary to Claude.
    print(out, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
