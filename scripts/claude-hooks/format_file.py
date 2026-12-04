#!/usr/bin/env python3
"""PostToolUse(Write|Edit|MultiEdit): format only the file that was just changed.

Uses project-local formatters when present; silently does nothing otherwise. Never fails the
tool call (formatting problems surface later in `scripts/verify.sh fast`). Java is formatted by the
build (e.g. Spotless) during verification, because per-file Maven invocations are too slow here.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
from common import project_dir, read_event  # noqa: E402

TIMEOUT = 20


def formatter_for(file: Path, root: Path) -> list[str] | None:
    suffix = file.suffix.lower()
    prettier = root / "node_modules" / ".bin" / "prettier"
    if suffix in {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".css", ".scss", ".json", ".md", ".yaml", ".yml", ".html"}:
        if prettier.exists():
            return [str(prettier), "--write", "--log-level", "warn", str(file)]
        return None
    if suffix == ".py" and shutil.which("ruff"):
        return ["ruff", "format", "--quiet", str(file)]
    if suffix == ".go" and shutil.which("gofmt"):
        return ["gofmt", "-w", str(file)]
    if suffix in {".tf", ".tfvars"} and shutil.which("terraform"):
        return ["terraform", "fmt", str(file)]
    return None


def main() -> int:
    event = read_event()
    path = (event.get("tool_input") or {}).get("file_path")
    if not path:
        return 0
    root = project_dir(event)
    file = Path(path)
    if not file.is_absolute():
        file = root / file
    try:
        file.resolve().relative_to(root.resolve())
    except ValueError:
        return 0  # never touch files outside the project
    if not file.exists():
        return 0
    cmd = formatter_for(file, root)
    if not cmd:
        return 0
    try:
        subprocess.run(cmd, cwd=root, capture_output=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
