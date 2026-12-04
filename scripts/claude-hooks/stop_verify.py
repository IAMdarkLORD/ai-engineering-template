#!/usr/bin/env python3
"""Stop hook: if code changed since the last successful fast verification, run it before Claude
finishes its turn. If it fails, block the stop so Claude must fix or honestly report the failure.

Cheap when nothing changed (fingerprint compare). Disabled when CLAUDE_STOP_VERIFY=off, when no
supported stack is configured, and on re-entry (stop_hook_active) to avoid loops.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
sys.path.insert(0, str(HERE.parent))
from common import project_dir, read_event  # noqa: E402


def main() -> int:
    if os.environ.get("CLAUDE_STOP_VERIFY", "fast").lower() == "off":
        return 0
    event = read_event()
    if event.get("stop_hook_active"):
        return 0
    root = project_dir(event)
    verify = root / "scripts" / "verify.sh"
    if not verify.exists() or not (root / ".git").exists():
        return 0

    import verify as v  # scripts/verify.py

    if not v.detect(root, "fast") and not (root / ".claude" / "verify.json").exists():
        return 0  # no stack yet (e.g. docs-only phase)

    current = v.fingerprint(root)
    latest = root / ".verification" / "latest-fast.json"
    if latest.exists():
        try:
            prev = json.loads(latest.read_text())
            if prev.get("fingerprint") == current and prev.get("verdict") != "FAIL":
                return 0  # nothing changed since a non-failing run
        except (json.JSONDecodeError, OSError):
            pass

    try:
        proc = subprocess.run([str(verify), "fast", "--quiet"], cwd=root, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        print(json.dumps({"decision": "block", "reason": "Fast verification timed out; report this to the user."}))
        return 0
    if proc.returncode != 0:
        print(json.dumps({
            "decision": "block",
            "reason": "Automatic fast verification FAILED after your changes. Do not report success. Either fix "
                      "the failures (without weakening tests) or tell the user exactly what fails:\n"
                      + (proc.stdout or "")[-2500:],
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
