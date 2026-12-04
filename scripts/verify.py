#!/usr/bin/env python3
"""Single verification entry point with auditable evidence.

Usage:  scripts/verify.sh [fast|full|security|migrations] [--json] [--quiet] [--strict]

  --strict    (CI) treat SKIPPED checks and "nothing executed" as failures

  fast        format check, lint, type check, unit tests, secret scan + migration check of changed files
  full        build + all tests (unit, integration, e2e scripts if defined) + fast checks
  security    secret scan of all tracked files, dependency audit tools if available
  migrations  review all migration files for destructive/locking statements

Stacks are auto-detected at the repo root and one directory below (e.g. backend/, frontend/):
Maven, Gradle, Node (npm/pnpm/yarn), Python, Go, Terraform. A project can add or replace checks
in .claude/verify.json:
  {"replace_autodetect": false,
   "fast": [{"name": "arch tests", "cmd": "./mvnw -B -q test -Dtest=ArchTest", "cwd": "backend"}],
   "full": [...], "security": [...]}

Every result is PASS, FAIL or SKIPPED(reason). A missing tool is SKIPPED, never PASS.
Exit code: 1 if any check failed, 0 otherwise. The verdict "NOT VERIFIED" means nothing ran.
Evidence: .verification/<timestamp>-<level>.log, .verification/latest.json, .verification/history.jsonl
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "claude-hooks" / "lib"))
from common import find_secrets, is_secret_file  # noqa: E402

LEVELS = ("fast", "full", "security", "migrations")
SKIP_DIRS = {
    ".git",
    "node_modules",
    "target",
    "build",
    "dist",
    ".next",
    ".venv",
    "venv",
    "__pycache__",
    ".verification",
    "docs",
    "evals",
    "global",
    ".github",
    ".claude",
    "scripts",
}


@dataclass
class Check:
    name: str
    cmd: list[str] | str
    cwd: Path
    level: str
    expect_empty_output: bool = False
    skip_reason: str | None = None


@dataclass
class Result:
    name: str
    command: str
    cwd: str
    status: str
    exit_code: int | None = None
    duration_s: float = 0.0
    detail: str = ""
    output_tail: list[str] = field(default_factory=list)


def which(tool: str, cwd: Path) -> str | None:
    local = cwd / tool
    if tool.startswith("./"):
        return str(local) if local.exists() else None
    return shutil.which(tool)


def git(root: Path, *args: str) -> str:
    try:
        r = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, timeout=30
        )
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def changed_files(root: Path) -> list[str]:
    files: set[str] = set()
    head = git(root, "rev-parse", "--verify", "HEAD").strip()
    if head:
        files.update(git(root, "diff", "--name-only", "HEAD").split())
    else:
        files.update(git(root, "ls-files").split())
    files.update(git(root, "ls-files", "--others", "--exclude-standard").split())
    return sorted(f for f in files if (root / f).is_file())


def tracked_files(root: Path) -> list[str]:
    out = git(root, "ls-files", "--cached", "--others", "--exclude-standard")
    if out:
        return sorted(f for f in out.split("\n") if f and (root / f).is_file())
    return sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file()
        and not (
            set(p.relative_to(root).parts)
            & {".git", "node_modules", "target", ".verification"}
        )
    )


# ----------------------------------------------------------------------------- stack detection
def candidate_dirs(root: Path) -> list[Path]:
    dirs = [root]
    for child in sorted(root.iterdir()):
        if (
            child.is_dir()
            and child.name not in SKIP_DIRS
            and not child.name.startswith(".")
        ):
            dirs.append(child)
    return dirs


def maven_checks(d: Path, level: str) -> list[Check]:
    mvn = "./mvnw" if (d / "mvnw").exists() else "mvn"
    pom = (d / "pom.xml").read_text(errors="replace")
    checks: list[Check] = []
    if level in ("fast", "full"):
        if "spotless-maven-plugin" in pom:
            checks.append(
                Check(
                    "maven: spotless:check",
                    [mvn, "-B", "-q", "spotless:check"],
                    d,
                    level,
                )
            )
        checks.append(
            Check(
                "maven: unit tests"
                if level == "fast"
                else "maven: verify (build + all tests)",
                [mvn, "-B", "test"] if level == "fast" else [mvn, "-B", "verify"],
                d,
                level,
            )
        )
    if level == "security":
        if "dependency-check-maven" in pom:
            checks.append(
                Check(
                    "maven: OWASP dependency-check",
                    [mvn, "-B", "dependency-check:check"],
                    d,
                    level,
                )
            )
        else:
            checks.append(
                Check(
                    "maven: dependency audit",
                    "",
                    d,
                    level,
                    skip_reason="dependency-check-maven plugin not configured",
                )
            )
    return checks


def gradle_checks(d: Path, level: str) -> list[Check]:
    g = "./gradlew" if (d / "gradlew").exists() else "gradle"
    if level == "fast":
        return [Check("gradle: test", [g, "test", "--console=plain"], d, level)]
    if level == "full":
        return [
            Check(
                "gradle: build (incl. check)", [g, "build", "--console=plain"], d, level
            )
        ]
    return []


def node_checks(d: Path, level: str) -> list[Check]:
    pkg = json.loads((d / "package.json").read_text())
    scripts = pkg.get("scripts", {})
    pm = (
        "pnpm"
        if (d / "pnpm-lock.yaml").exists()
        else "yarn"
        if (d / "yarn.lock").exists()
        else "npm"
    )
    needs_deps = bool(pkg.get("dependencies") or pkg.get("devDependencies"))
    missing = needs_deps and not (d / "node_modules").exists()
    reason = f"dependencies not installed (run `{pm} install`)" if missing else None

    def run(script: str) -> list[str]:
        return [pm, "run", script] if pm != "yarn" else ["yarn", script]

    wanted = {
        "fast": [
            "format:check",
            "format-check",
            "lint",
            "typecheck",
            "type-check",
            "test",
        ],
        "full": [
            "format:check",
            "format-check",
            "lint",
            "typecheck",
            "type-check",
            "build",
            "test",
            "test:integration",
            "test:e2e",
            "e2e",
        ],
    }.get(level, [])
    checks = [
        Check(f"node: {s}", run(s), d, level, skip_reason=reason)
        for s in wanted
        if s in scripts
    ]
    if level in ("fast", "full") and "test" not in scripts:
        checks.append(
            Check(
                "node: test",
                "",
                d,
                level,
                skip_reason="no `test` script in package.json",
            )
        )
    if level == "security":
        checks.append(
            Check(
                "node: dependency audit",
                [pm, "audit", "--audit-level=high"],
                d,
                level,
                skip_reason=reason,
            )
        )
    return checks


def python_checks(d: Path, level: str) -> list[Check]:
    py = (
        str(d / ".venv/bin/python")
        if (d / ".venv/bin/python").exists()
        else (shutil.which("python3") or "python3")
    )
    checks: list[Check] = []

    def has_module(mod: str) -> bool:
        try:
            return (
                subprocess.run(
                    [py, "-c", f"import {mod}"], capture_output=True, timeout=20
                ).returncode
                == 0
            )
        except (OSError, subprocess.TimeoutExpired):
            return False

    ruff = shutil.which("ruff") or (
        str(d / ".venv/bin/ruff") if (d / ".venv/bin/ruff").exists() else None
    )
    if level in ("fast", "full"):
        if ruff:
            checks.append(
                Check(
                    "python: ruff format --check",
                    [ruff, "format", "--check", "."],
                    d,
                    level,
                )
            )
            checks.append(Check("python: ruff lint", [ruff, "check", "."], d, level))
        else:
            checks.append(
                Check(
                    "python: lint/format",
                    "",
                    d,
                    level,
                    skip_reason="ruff not installed",
                )
            )
        if has_module("pytest"):
            cmd = [py, "-m", "pytest", "-q"] + (
                ["-m", "not integration and not e2e"] if level == "fast" else []
            )
            checks.append(Check(f"python: pytest ({level})", cmd, d, level))
        else:
            checks.append(
                Check(
                    "python: pytest", "", d, level, skip_reason="pytest not installed"
                )
            )
    if level == "security":
        audit = shutil.which("pip-audit")
        checks.append(
            Check(
                "python: pip-audit",
                [audit] if audit else "",
                d,
                level,
                skip_reason=None if audit else "pip-audit not installed",
            )
        )
    return checks


def go_checks(d: Path, level: str) -> list[Check]:
    if level == "fast":
        return [
            Check(
                "go: gofmt -l", ["gofmt", "-l", "."], d, level, expect_empty_output=True
            ),
            Check("go: vet", ["go", "vet", "./..."], d, level),
            Check("go: test", ["go", "test", "./..."], d, level),
        ]
    if level == "full":
        return [
            Check("go: build", ["go", "build", "./..."], d, level),
            Check("go: test -race", ["go", "test", "-race", "./..."], d, level),
        ]
    return []


def terraform_checks(d: Path, level: str) -> list[Check]:
    if level in ("fast", "full"):
        return [
            Check(
                "terraform: fmt -check",
                ["terraform", "fmt", "-check", "-recursive"],
                d,
                level,
            )
        ]
    return []


def detect(root: Path, level: str) -> list[Check]:
    checks: list[Check] = []
    for d in candidate_dirs(root):
        if (d / "pom.xml").exists():
            checks += maven_checks(d, level)
        elif (d / "build.gradle").exists() or (d / "build.gradle.kts").exists():
            checks += gradle_checks(d, level)
        if (d / "package.json").exists():
            checks += node_checks(d, level)
        if any(
            (d / f).exists() for f in ("pyproject.toml", "requirements.txt", "setup.py")
        ):
            checks += python_checks(d, level)
        if (d / "go.mod").exists():
            checks += go_checks(d, level)
        if any(d.glob("*.tf")) or (
            d.name in {"infra", "terraform", "iac"} and any(d.rglob("*.tf"))
        ):
            checks += terraform_checks(d, level)
    return checks


def custom_checks(root: Path, level: str) -> tuple[list[Check], bool]:
    cfg_path = root / ".claude" / "verify.json"
    if not cfg_path.exists():
        return [], False
    cfg = json.loads(cfg_path.read_text())
    out = [
        Check(f"custom: {c['name']}", c["cmd"], root / c.get("cwd", "."), level)
        for c in cfg.get(level, [])
    ]
    return out, bool(cfg.get("replace_autodetect"))


# ----------------------------------------------------------------------------- execution
def run_check(c: Check, log, timeout: int) -> Result:
    cmd_str = c.cmd if isinstance(c.cmd, str) else " ".join(c.cmd)
    rel_cwd = os.path.relpath(c.cwd)
    if c.skip_reason:
        return Result(c.name, cmd_str, rel_cwd, "SKIPPED", detail=c.skip_reason)
    exe = c.cmd.split()[0] if isinstance(c.cmd, str) else c.cmd[0]
    if not isinstance(c.cmd, str) and not which(exe, c.cwd) and not Path(exe).exists():
        return Result(
            c.name, cmd_str, rel_cwd, "SKIPPED", detail=f"`{exe}` not installed"
        )
    start = time.monotonic()
    log.write(f"\n===== {c.name}\n$ (cd {rel_cwd} && {cmd_str})\n")
    log.flush()
    try:
        proc = subprocess.run(
            c.cmd,
            cwd=c.cwd,
            shell=isinstance(c.cmd, str),
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "CI": "1"},
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        code = proc.returncode
    except subprocess.TimeoutExpired:
        output, code = f"TIMEOUT after {timeout}s", 124
    except OSError as e:
        return Result(
            c.name, cmd_str, rel_cwd, "SKIPPED", detail=f"could not execute: {e}"
        )
    log.write(output + f"\n[exit {code}]\n")
    ok = code == 0 and (not c.expect_empty_output or not output.strip())
    lines = [ln for ln in output.strip().splitlines() if ln.strip()]
    return Result(
        c.name,
        cmd_str,
        rel_cwd,
        "PASS" if ok else "FAIL",
        code,
        round(time.monotonic() - start, 2),
        output_tail=lines[-15:],
    )


def secret_scan(root: Path, files: list[str], label: str) -> Result:
    findings = []
    for rel in files:
        if is_secret_file(rel):
            findings.append(f"{rel}: secret-like file is tracked/untracked-not-ignored")
            continue
        p = root / rel
        try:
            if p.stat().st_size > 2_000_000:
                continue
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        findings += [f"{rel}:{n}: {name}" for n, name in find_secrets(text)]
    return Result(
        f"secret scan ({label}, {len(files)} files)",
        "builtin",
        ".",
        "FAIL" if findings else "PASS",
        1 if findings else 0,
        output_tail=findings[:20],
    )


def migration_scan(root: Path, files: list[str] | None) -> Result:
    sys.path.insert(0, str(HERE / "claude-hooks"))
    import check_migration as cm  # noqa: E402

    candidates = files if files is not None else tracked_files(root)
    migs = [f for f in candidates if cm.is_migration(f)]
    if not migs:
        return Result(
            "migration review",
            "builtin",
            ".",
            "SKIPPED",
            detail="no migration files in scope",
        )
    problems = [p for f in migs for p in cm.check(root, f)]
    return Result(
        f"migration review ({len(migs)} files)",
        "builtin",
        ".",
        "FAIL" if problems else "PASS",
        1 if problems else 0,
        output_tail=problems[:20],
    )


def fingerprint(root: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    h.update(git(root, "rev-parse", "HEAD").encode())
    h.update(git(root, "status", "--porcelain").encode())
    h.update(
        git(root, "diff", "HEAD").encode()
        if git(root, "rev-parse", "--verify", "HEAD")
        else b""
    )
    for rel in git(root, "ls-files", "--others", "--exclude-standard").split():
        try:
            h.update((root / rel).read_bytes()[:1_000_000])
        except OSError:
            pass
    return h.hexdigest()


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    level = args[0] if args else "fast"
    as_json = "--json" in argv
    quiet = "--quiet" in argv
    strict = "--strict" in argv
    if level not in LEVELS:
        print(__doc__)
        return 64
    root = Path(
        os.environ.get("CLAUDE_PROJECT_DIR")
        or git(Path.cwd(), "rev-parse", "--show-toplevel").strip()
        or Path.cwd()
    )
    os.chdir(root)
    evidence = root / ".verification"
    evidence.mkdir(exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_path = (
        evidence / f"{stamp}-{level}-{os.getpid()}.log"
    )  # pid: runs in the same second never collide
    timeout = 600 if level == "fast" else 3600

    results: list[Result] = []
    with log_path.open("w") as log:
        log.write(
            f"verify level={level} root={root} head={git(root, 'rev-parse', '--short', 'HEAD').strip() or 'none'}\n"
        )
        if level in ("fast", "full"):
            scope = changed_files(root)
            results.append(secret_scan(root, scope, "changed files"))
            results.append(migration_scan(root, scope))
        if level == "security":
            results.append(secret_scan(root, tracked_files(root), "all files"))
            gl = shutil.which("gitleaks")
            results.append(
                run_check(
                    Check(
                        "gitleaks",
                        [gl, "detect", "--no-banner", "--redact"] if gl else "",
                        root,
                        level,
                        skip_reason=None if gl else "gitleaks not installed",
                    ),
                    log,
                    timeout,
                )
            )
        if level == "migrations":
            results.append(migration_scan(root, None))
        custom, replace = custom_checks(root, level)
        checks = custom + ([] if replace else detect(root, level))
        if level in ("fast", "full") and not checks:
            results.append(
                Result(
                    "build/test",
                    "-",
                    ".",
                    "SKIPPED",
                    detail="no supported stack detected and no .claude/verify.json",
                )
            )
        for c in checks:
            results.append(run_check(c, log, timeout))

    failed = [r for r in results if r.status == "FAIL"]
    executed = [
        r for r in results if r.status in ("PASS", "FAIL") and r.command != "builtin"
    ]
    if strict:
        failed += [
            r for r in results if r.status == "SKIPPED" and r.name != "migration review"
        ]
        if not executed:
            failed.append(
                Result(
                    "strict mode",
                    "-",
                    ".",
                    "FAIL",
                    detail="no build/test checks executed",
                )
            )
    verdict = (
        "FAIL"
        if failed
        else ("PASS" if executed else "NOT VERIFIED (no build/test checks executed)")
    )
    summary = {
        "level": level,
        "verdict": verdict,
        "timestamp": stamp,
        "git_head": git(root, "rev-parse", "HEAD").strip() or None,
        "fingerprint": fingerprint(root),
        "log": str(log_path.relative_to(root)),
        "results": [asdict(r) for r in results],
    }
    (evidence / "latest.json").write_text(json.dumps(summary, indent=2))
    (evidence / f"latest-{level}.json").write_text(json.dumps(summary, indent=2))
    with (evidence / "history.jsonl").open("a") as h:
        h.write(
            json.dumps(
                {
                    k: summary[k]
                    for k in ("level", "verdict", "timestamp", "git_head", "log")
                }
            )
            + "\n"
        )

    if as_json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"VERIFICATION ({level}) — {verdict}")
        for r in results:
            extra = f" — {r.detail}" if r.detail else ""
            code = (
                f" exit={r.exit_code}"
                if r.exit_code is not None and r.command != "builtin"
                else ""
            )
            print(f"  [{r.status:7}] {r.name}{code}{extra}")
            if r.status == "FAIL" and not quiet:
                for ln in r.output_tail:
                    print(f"            {ln}")
        print(f"  evidence: {log_path.relative_to(root)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
