#!/usr/bin/env python3
"""PreToolUse(Bash) guard: deny catastrophic commands, require approval for risky ones.

Complements permission rules in .claude/settings.json (defence in depth): regexes here see
inside compound commands, pipes and subshells. Fast (no subprocesses). Never prints secrets.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
from common import pre_tool_decision, read_event  # noqa: E402

# (regex, reason) — evaluated against the full command string.
DENY: list[tuple[str, str]] = [
    (
        r"\brm\s+(-[a-zA-Z]*[rR][a-zA-Z]*\s+)+(--\s+)?(/|~|\$HOME|/\*|~/\*|\.\./?)\s*($|[;&|])",
        "Recursive delete of a root, home or parent directory is never allowed.",
    ),
    (
        r"\bgit\s+push\b[^;&|]*(\s--force\b|\s-f\b|\s\+)[^;&|]*\b(main|master|production|prod|release)\b",
        "Force-pushing to a protected branch is never allowed.",
    ),
    (
        r"\b(mkfs(\.\w+)?|diskutil\s+(erase\w*|partitionDisk))\b",
        "Disk formatting is never allowed.",
    ),
    (r"\bdd\b[^;&|]*\bof=/dev/", "Writing raw devices is never allowed."),
    (
        r"\b(cat|less|more|head|tail|bat|strings|xxd|base64)\b(?!\s*>)[^;&|>\n]*(^|[\s/'\"])\.env(\.(local|production|prod|staging))?\b(?!\.(example|sample|template))",
        "Printing .env files would expose secrets. Use .env.example or ask the user.",
    ),
    (
        r"\b(cat|less|head|tail)\b[^;&|]*(~|\$HOME)/\.(ssh|aws|gnupg)/",
        "Reading credential stores is never allowed.",
    ),
    (r"\bchmod\s+(-R\s+)?777\s+/", "World-writable system paths are never allowed."),
]

ASK: list[tuple[str, str]] = [
    (r"\bgit\s+push\b", "git push publishes code — needs explicit approval."),
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard discards work."),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f", "git clean -f deletes untracked files."),
    (r"\bgit\s+branch\s+-D\b", "Force-deleting a branch."),
    (
        r"\bgit\s+(checkout|restore)\s+(--\s+)?\.(\s|$)",
        "Discards all uncommitted changes.",
    ),
    (r"\bgit\s+filter-(branch|repo)\b", "Rewrites history."),
    (
        r"\bgh\s+repo\s+(create|delete|archive|rename|edit)\b",
        "Creates/changes a remote repository.",
    ),
    (
        r"\bgh\s+(release\s+create|pr\s+merge|secret\s+set|workflow\s+run)\b",
        "Outward-facing GitHub action.",
    ),
    (
        r"\bterraform\s+(apply|destroy|import|taint|state\s+(rm|mv|push))\b",
        "Changes real infrastructure/state.",
    ),
    (
        r"\b(kubectl|oc)\s+(delete|apply|replace|scale|rollout|drain|cordon|patch|edit)\b",
        "Changes a cluster.",
    ),
    (
        r"\bhelm\s+(install|upgrade|uninstall|rollback|delete)\b",
        "Changes a cluster release.",
    ),
    (
        r"\baws\s+\S+\s+(delete|terminate|remove|rm|rb|put-bucket-policy|update-|modify-|create-)",
        "Changes AWS resources.",
    ),
    (
        r"\b(psql|mysql|mariadb|sqlcmd|mongosh|mongo|cqlsh)\b.*\b(drop|truncate|delete\s+from|alter\s+table|update\s+\w+\s+set|dropDatabase|deleteMany|drop\(\))",
        "Destructive or bulk database statement.",
    ),
    (
        r"\bredis-cli\b.*\b(flushall|flushdb|del|unlink|config\s+set)\b",
        "Destructive Redis command.",
    ),
    (
        r"\b(flyway|mvn\s+[^;&|]*flyway:)\s*(clean|repair|undo)\b|\bliquibase\s+(drop-all|rollback)",
        "Destructive migration tool command.",
    ),
    (
        r"\bdocker\s+(system\s+prune|volume\s+(rm|prune)|image\s+prune\s+-a|rm\s+-f)\b",
        "Deletes Docker data.",
    ),
    (
        r"\b(npm|pnpm|yarn)\s+publish\b|\bmvn\b[^;&|]*\bdeploy\b|\btwine\s+upload\b|\bcargo\s+publish\b",
        "Publishes a package.",
    ),
    (
        r"\b(vercel|netlify|fly|flyctl|railway|heroku|serverless|sls|cdk|sam|eb)\b[^;&|]*\b(deploy|--prod|up|release)\b",
        "Deployment command.",
    ),
    (
        r"(^|[\s/])deploy[\w.-]*\.sh\b|\b(prod|production)\b[^;&|]*\b(deploy|migrate|release)\b|\b(deploy|migrate|release)\b[^;&|]*\b(prod|production)\b",
        "Looks like a production deploy/migration.",
    ),
    (
        r"\b(curl|wget)\b[^|]*\|\s*(sudo\s+)?(ba|z)?sh\b",
        "Piping a remote script into a shell.",
    ),
    (r"\bsudo\b", "Elevated privileges."),
    (
        r"\brm\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*[rR]",
        "Recursive delete — confirm the target.",
    ),
    (
        r"(^|[;&|]\s*)(printenv|env|set)\s*($|[;&|])|\becho\b[^;&|]*\$\{?\w*(SECRET|TOKEN|PASSWORD|API_KEY|PRIVATE)",
        "May print secrets from the environment.",
    ),
]

# Recursive deletes of well-known build output are routine; don't prompt for them.
SAFE_RM = re.compile(
    r"^\s*rm\s+-[a-zA-Z]*[rR][a-zA-Z]*\s+((\./)?(target|build|dist|out|node_modules|\.next|\.turbo|coverage|"
    r"\.pytest_cache|__pycache__|\.gradle|\.verification|tmp)/?\s*)+$"
)


HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(?=\n|$)", re.S)


def strip_heredocs(command: str) -> str:
    """Heredoc bodies are data (file contents), not commands — don't pattern-match inside them."""
    return HEREDOC_RE.sub("<<HEREDOC", command)


def classify(command: str) -> tuple[str, str] | None:
    command = strip_heredocs(command)
    for pattern, reason in DENY:
        if re.search(pattern, command, re.I):
            return "deny", reason
    for pattern, reason in ASK:
        if re.search(pattern, command, re.I):
            if reason.startswith("Recursive delete") and all(
                SAFE_RM.match(part)
                for part in re.split(r"&&|;|\|\|", command)
                if "rm " in part
            ):
                continue
            return "ask", reason
    return None


def main() -> int:
    event = read_event()
    command = (event.get("tool_input") or {}).get("command") or ""
    if not command:
        return 0
    result = classify(command)
    if result:
        decision, reason = result
        pre_tool_decision(decision, f"[guard_bash] {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
