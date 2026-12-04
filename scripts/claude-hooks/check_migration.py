#!/usr/bin/env python3
"""Validate database migration files.

Modes:
  * Hook (PostToolUse Write|Edit|MultiEdit): reads the event from stdin; if the edited file is a
    migration, reports problems to Claude via exit 2 (stderr) so they are reviewed, not ignored.
  * CLI: `check_migration.py --all [root]` checks every migration (used by `scripts/verify.sh`).

Checks: Flyway naming, editing an already-committed migration, destructive or locking statements.
Findings are review prompts, not proof of safety — a human must review generated migrations.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
from common import project_dir, read_event  # noqa: E402

MIGRATION_DIR_RE = re.compile(r"(^|/)(db/migration|migrations?|changelog|flyway|liquibase)(/|$)", re.I)
FLYWAY_NAME_RE = re.compile(r"^(V\d+(?:[._]\d+)*__\w[\w\-]*|R__\w[\w\-]*|U\d+(?:[._]\d+)*__\w[\w\-]*)\.sql$")

RULES: list[tuple[str, str]] = [
    (r"\bdrop\s+(table|schema|database|column|index)\b(?!.*\bconcurrently\b)", "DROP statement — data loss; needs approval and an expand/contract plan"),
    (r"\btruncate\b", "TRUNCATE — data loss; needs approval"),
    (r"\bdelete\s+from\s+\w+(\s*;|\s*$)", "DELETE without WHERE"),
    (r"\bupdate\s+\w+\s+set\b(?![^;]*\bwhere\b)", "UPDATE without WHERE"),
    (r"\balter\s+table\b[^;]*\balter\s+column\b[^;]*\btype\b", "Column type change — may rewrite/lock the table"),
    (r"\balter\s+table\b[^;]*\brename\b", "Rename — breaks running (N-1) code; use expand/contract"),
    (r"\bcreate\s+(unique\s+)?index\b(?![^;]*\bconcurrently\b)", "Index without CONCURRENTLY — locks writes on large PostgreSQL tables"),
    (r"\badd\s+(constraint\s+\w+\s+)?foreign\s+key\b(?![^;]*\bnot\s+valid\b)", "FK without NOT VALID — validates under lock on large tables"),
    (r"\badd\s+column\b[^;]*\bnot\s+null\b(?![^;]*\bdefault\b)", "ADD COLUMN NOT NULL without DEFAULT fails on non-empty tables"),
]


def is_migration(rel: str) -> bool:
    return rel.lower().endswith((".sql", ".xml", ".yaml", ".yml")) and bool(MIGRATION_DIR_RE.search(rel))


def strip_sql_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", sql)


def committed_and_changed(root: Path, rel: str) -> bool:
    try:
        head = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=root, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    if head.returncode != 0:
        return False  # new file or no git
    current = (root / rel).read_text(encoding="utf-8", errors="replace")
    return head.stdout != current


def check(root: Path, rel: str) -> list[str]:
    problems: list[str] = []
    path = root / rel
    if not path.exists():
        return problems
    name = path.name
    if "db/migration" in rel.replace("\\", "/") and name.endswith(".sql") and not FLYWAY_NAME_RE.match(name):
        problems.append(f"{rel}: name does not follow Flyway convention V<version>__<description>.sql")
    if committed_and_changed(root, rel):
        problems.append(f"{rel}: modifies a migration that is already committed — never edit applied migrations; add a new one")
    if name.endswith(".sql"):
        sql = strip_sql_comments(path.read_text(encoding="utf-8", errors="replace")).lower()
        for pattern, message in RULES:
            if re.search(pattern, sql, re.I | re.M):
                problems.append(f"{rel}: {message}")
    return problems


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        root = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd()
        files = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
                 and not any(part in {".git", "node_modules", "target", "build"} for part in p.parts)]
        problems = [msg for rel in files if is_migration(rel) for msg in check(root, rel)]
        for p in problems:
            print(f"REVIEW: {p}")
        print(f"migration check: {len(problems)} finding(s)")
        return 1 if problems else 0

    event = read_event()
    path = (event.get("tool_input") or {}).get("file_path")
    if not path:
        return 0
    root = project_dir(event)
    try:
        rel = Path(path).resolve().relative_to(root.resolve()).as_posix() if Path(path).is_absolute() else path
    except ValueError:
        return 0
    if not is_migration(rel):
        return 0
    problems = check(root, rel)
    if problems:
        print(
            "[check_migration] Migration needs review before it is applied:\n- "
            + "\n- ".join(problems)
            + "\nExplain the risk to the user and get approval for destructive or locking changes.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
