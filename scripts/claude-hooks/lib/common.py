"""Shared helpers for Claude Code hook scripts (stdlib only, Python 3.9+).

Hook protocol (Claude Code): JSON event on stdin; exit 0 = no decision / allow normal flow;
exit 2 = blocking error with stderr shown to Claude; JSON on stdout with
hookSpecificOutput.permissionDecision = allow|deny|ask for PreToolUse.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Iterable

# ---------------------------------------------------------------------------
# Secret detection. Patterns are deliberately specific to keep false positives low.
# A line containing "secret-scan: allow" is ignored (use sparingly, with a reason).
# ---------------------------------------------------------------------------
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Private key block", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI-style API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Stripe live key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("Credentials in URL", re.compile(r"\b[a-z][a-z0-9+.\-]*://[^\s/:@'\"]+:[^\s/@'\"$]{6,}@[^\s'\"]+", re.I)),
    (
        "Hard-coded secret assignment",
        re.compile(
            r"""(?ix)
            \b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|client[_-]?secret|private[_-]?key)\b
            \s*[:=]\s*
            (['"])(?!\$\{|<|\{\{|changeme|example|dummy|test|xxx|\*+)([^'"\s]{12,})\1
            """
        ),
    ),
]

ALLOW_MARKER = "secret-scan: allow"


def find_secrets(text: str) -> list[tuple[int, str]]:
    """Return (line_number, pattern_name) for each finding. Never returns the secret itself."""
    findings: list[tuple[int, str]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if ALLOW_MARKER in line:
            continue
        for name, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append((lineno, name))
                break
    return findings


SECRET_FILE_RE = re.compile(
    r"(^|/)(\.env(\.(local|production|prod|staging|development|dev|test))?(\.local)?|"
    r".*\.(pem|key|p12|pfx|jks|keystore)|id_(rsa|dsa|ecdsa|ed25519)|credentials(\.json)?|"
    r"\.npmrc|\.pypirc|\.netrc|secrets?\.(ya?ml|json|properties))$",
    re.I,
)
SAFE_SECRET_FILE_RE = re.compile(r"(\.example|\.sample|\.template|\.dist)$", re.I)


def is_secret_file(path: str) -> bool:
    p = path.replace("\\", "/")
    return bool(SECRET_FILE_RE.search(p)) and not SAFE_SECRET_FILE_RE.search(p)


# ---------------------------------------------------------------------------
# Hook I/O
# ---------------------------------------------------------------------------
def read_event() -> dict:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def project_dir(event: dict | None = None) -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    if event and event.get("cwd"):
        return Path(event["cwd"])
    return Path.cwd()


def pre_tool_decision(decision: str, reason: str) -> None:
    """Emit a PreToolUse permission decision and exit 0."""
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


def block(reason: str) -> None:
    """Exit 2: blocking error; stderr is fed back to Claude."""
    print(reason, file=sys.stderr)
    sys.exit(2)


def written_texts(tool_input: dict) -> Iterable[str]:
    """Yield the new text a Write/Edit/MultiEdit call would introduce."""
    for key in ("content", "new_string"):
        val = tool_input.get(key)
        if isinstance(val, str):
            yield val
    for edit in tool_input.get("edits") or []:
        if isinstance(edit, dict) and isinstance(edit.get("new_string"), str):
            yield edit["new_string"]
