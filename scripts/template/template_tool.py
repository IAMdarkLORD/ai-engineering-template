#!/usr/bin/env python3
"""ai-engineering-template tool: create projects, sync them with the template, verify both.

Standard library only. Never overwrites existing files without an explicit per-file command.

  init    <dest> --name NAME [--stack java-maven,node,python|none] [--no-git]
          Create a new project from the template. Refuses if <dest> exists. Does not copy .git or
          template-only files (.template-exclude). Writes .template-lock.json for future syncs.
  adopt   <dir> --name NAME [--stack ...] [--yes]
          For a repo created with `gh repo create --template`: show (default) or perform (--yes) the
          conversion into a project (remove template-only files, render, write the lock).
  status  --project DIR [--json]        Three-way comparison project ⇄ lock ⇄ current template.
  diff    --project DIR FILE...         Unified diff: project file vs current template version.
  apply   --project DIR FILE... [--allow-conflict] [--allow-delete]
          Update listed files from the template (backups in .template-sync-backup/<ts>/).
  accept  --project DIR FILE...         Keep the project's version but mark the current template
                                        version as reviewed (resolves 'conflict' / 'project-modified').
  verify  [--project DIR]               Validate the template (default) or a generated project.

Template location: --template DIR, else $AI_ENGINEERING_TEMPLATE, else this script's repo.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_REPO = Path(__file__).resolve().parents[2]
LOCK = ".template-lock.json"
BACKUP_DIR = ".template-sync-backup"
STACKS = {"none", "java-maven", "node", "python"}
TEMPLATE_ONLY_RE = re.compile(
    r"[ \t]*(?:<!--|#)\s*template-only:start\s*(?:-->)?.*?(?:<!--|#)\s*template-only:end\s*(?:-->)?[ \t]*\n?",
    re.S,
)
PLACEHOLDER_RE = re.compile(r"\{\{(PROJECT_NAME|PROJECT_SLUG|STACK|CREATED)\}\}")
TEXT_SUFFIXES = {
    ".md",
    ".json",
    ".yml",
    ".yaml",
    ".txt",
    ".py",
    ".sh",
    ".toml",
    ".gitignore",
    "",
}


# ----------------------------------------------------------------------------- helpers
def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def template_root(arg: str | None) -> Path:
    root = (
        Path(arg or os.environ.get("AI_ENGINEERING_TEMPLATE") or SCRIPT_REPO)
        .expanduser()
        .resolve()
    )
    if not (root / "TEMPLATE_VERSION").exists():
        die(f"{root} is not an ai-engineering-template (TEMPLATE_VERSION missing)")
    return root


def run_git(cwd: Path, *args: str) -> tuple[int, str]:
    try:
        p = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60
        )
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def template_version(t: Path) -> str:
    return (t / "TEMPLATE_VERSION").read_text().strip()


def template_commit(t: Path) -> str | None:
    code, out = run_git(t, "rev-parse", "HEAD")
    if code != 0:
        return None
    _, dirty = run_git(t, "status", "--porcelain")
    return out + ("-dirty" if dirty else "")


def load_excludes(t: Path) -> list[str]:
    f = t / ".template-exclude"
    if not f.exists():
        return []
    return [
        ln.strip()
        for ln in f.read_text().splitlines()
        if ln.strip() and not ln.startswith("#")
    ]


def excluded(rel: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if pat.endswith("/"):
            if rel == pat[:-1] or rel.startswith(pat):
                return True
        elif fnmatch.fnmatch(rel, pat):
            return True
    return False


def template_files(t: Path) -> list[str]:
    code, out = run_git(t, "ls-files", "--cached", "--others", "--exclude-standard")
    if code == 0 and out:
        files = [f for f in out.splitlines() if (t / f).is_file()]
    else:
        files = [
            p.relative_to(t).as_posix()
            for p in t.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(t).parts
        ]
    return sorted(files)


def is_text(path: Path) -> bool:
    return path.suffix in TEXT_SUFFIXES or path.name.startswith(".")


def render(data: bytes, rel: str, variables: dict) -> bytes:
    if not is_text(Path(rel)):
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    stripped = TEMPLATE_ONLY_RE.sub("", text)
    if stripped != text:
        stripped = re.sub(r"\n{3,}", "\n\n", stripped)
    text = stripped
    text = PLACEHOLDER_RE.sub(
        lambda m: str(variables.get(m.group(1), m.group(0))), text
    )
    return text.encode("utf-8")


def mapping(t: Path, stacks: list[str]) -> dict[str, str]:
    """project_path -> template_path for all managed files."""
    patterns = load_excludes(t)
    out: dict[str, str] = {}
    for rel in template_files(t):
        if rel.startswith("scaffold/"):
            out[rel[len("scaffold/") :]] = rel
        elif not excluded(rel, patterns):
            out[rel] = rel
    for s in stacks:
        src = f".github/workflow-templates/{s}.yml"
        if (t / src).exists():
            out[f".github/workflows/ci-{s}.yml"] = src
    return out


def parse_stacks(value: str) -> list[str]:
    stacks = [s.strip() for s in value.split(",") if s.strip()]
    bad = [s for s in stacks if s not in STACKS]
    if bad:
        die(f"unknown stack(s) {bad}; choose from {sorted(STACKS)}")
    return [s for s in stacks if s != "none"]


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        die("project name must contain letters or digits")
    return slug


def build_files(
    t: Path, variables: dict, stacks: list[str]
) -> dict[str, tuple[str, bytes, int]]:
    files = {}
    for proj, src in mapping(t, stacks).items():
        data = render((t / src).read_bytes(), src, variables)
        files[proj] = (src, data, (t / src).stat().st_mode & 0o777)
    return files


def write_lock(
    dest: Path, t: Path, variables: dict, stacks: list[str], files: dict
) -> None:
    lock = {
        "template_version": template_version(t),
        "template_commit": template_commit(t),
        "template_source": "ai-engineering-template",
        "stacks": stacks,
        "variables": variables,
        "synced_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "files": {
            p: {"source": src, "sha256": sha256(data)}
            for p, (src, data, _) in sorted(files.items())
        },
    }
    (dest / LOCK).write_text(json.dumps(lock, indent=2) + "\n")


def next_steps(dest: Path) -> None:
    print(f"""
Next steps:
  cd "{dest}"
  claude                      # start Claude Code in the new project
  > /engineering-orchestrator # lifecycle entry (state in docs/engineering/)
  > /product-discovery        # PRD → docs/product/
  > /system-architecture      # HLD/LLD → docs/architecture/
  scripts/verify.sh fast      # verification entry point (evidence in .verification/)
Nothing was committed or pushed.""")


# ----------------------------------------------------------------------------- commands
def cmd_init(a: argparse.Namespace) -> int:
    t = template_root(a.template)
    dest = Path(a.dest).expanduser().resolve()
    if dest.exists() or dest.is_symlink():
        die(
            f"{dest} already exists — refusing to overwrite. Choose a new directory.", 3
        )
    if not dest.parent.exists():
        die(f"parent directory {dest.parent} does not exist")
    try:
        dest.relative_to(t)
        die("destination is inside the template repository; choose a path outside it")
    except ValueError:
        pass
    stacks = parse_stacks(a.stack)
    variables = {
        "PROJECT_NAME": a.name,
        "PROJECT_SLUG": slugify(a.name),
        "STACK": ", ".join(stacks) or "not selected yet",
        "CREATED": dt.datetime.now(dt.timezone.utc).date().isoformat(),
    }
    files = build_files(t, variables, stacks)

    staging = Path(tempfile.mkdtemp(prefix=f".{dest.name}.tmp-", dir=dest.parent))
    try:
        for proj, (_, data, mode) in files.items():
            out = staging / proj
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            os.chmod(out, mode)
        for d in (
            "docs/product",
            "docs/architecture/adr",
            "docs/architecture/baseline",
            "docs/runbooks",
            "docs/engineering/lessons",
        ):
            (staging / d).mkdir(parents=True, exist_ok=True)
            (staging / d / ".gitkeep").touch()
        write_lock(staging, t, variables, stacks, files)
        if dest.exists():  # race: created meanwhile
            die(
                f"{dest} appeared during initialisation — aborting without touching it",
                3,
            )
        staging.rename(dest)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)  # only our own temporary directory
        raise
    if not a.no_git:
        run_git(dest, "init", "-q", "-b", "main")
    print(
        f"Created {dest} from template v{template_version(t)} with {len(files)} files; stacks: {stacks or 'none'}"
    )
    if stacks:
        print(
            "CI workflows: "
            + ", ".join(f".github/workflows/ci-{s}.yml" for s in stacks)
        )
    next_steps(dest)
    return 0


def cmd_adopt(a: argparse.Namespace) -> int:
    t = template_root(a.template)
    d = Path(a.dir).expanduser().resolve()
    if not (d / "TEMPLATE_VERSION").exists():
        die(
            f"{d} does not look like a fresh copy of the template (TEMPLATE_VERSION missing)"
        )
    if (d / LOCK).exists():
        die(f"{d} already has {LOCK}; use status/apply instead")
    stacks = parse_stacks(a.stack)
    variables = {
        "PROJECT_NAME": a.name,
        "PROJECT_SLUG": slugify(a.name),
        "STACK": ", ".join(stacks) or "not selected yet",
        "CREATED": dt.datetime.now(dt.timezone.utc).date().isoformat(),
    }
    files = build_files(t, variables, stacks)
    current = {
        p.relative_to(d).as_posix()
        for p in d.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(d).parts
    }
    to_remove = sorted(f for f in current if f not in files)
    to_write = sorted(
        p
        for p, (_, data, _) in files.items()
        if not (d / p).exists() or (d / p).read_bytes() != data
    )
    print(f"Adopt {d} as project '{a.name}' (template v{template_version(t)}):")
    print(f"  files to REMOVE (template-only): {len(to_remove)}")
    for f in to_remove:
        print(f"    - {f}")
    print(f"  files to WRITE/RENDER: {len(to_write)}")
    for f in to_write:
        print(f"    + {f}")
    if not a.yes:
        print(
            "\nDry run. Re-run with --yes to perform these changes (nothing is committed or pushed)."
        )
        return 0
    for f in to_remove:
        (d / f).unlink()
    for p in to_write:
        _src, data, mode = files[p]
        (d / p).parent.mkdir(parents=True, exist_ok=True)
        (d / p).write_bytes(data)
        os.chmod(d / p, mode)
    for sub in sorted({str(Path(f).parent) for f in to_remove}, key=len, reverse=True):
        try:
            (d / sub).rmdir()
        except OSError:
            pass
    write_lock(d, t, variables, stacks, files)
    print("Adopted. Review with `git status` and commit when satisfied.")
    return 0


def load_lock(project: Path) -> dict:
    f = project / LOCK
    if not f.exists():
        die(
            f"{f} not found — this project was not created from the template (or the lock was removed)"
        )
    return json.loads(f.read_text())


def classify(
    project: Path, t: Path, lock: dict | None = None
) -> tuple[dict, list[dict]]:
    lock = lock if lock is not None else load_lock(project)
    stacks = lock.get("stacks", [])
    new = build_files(t, lock["variables"], stacks)
    base = lock["files"]
    rows = []
    for p in sorted(set(new) | set(base)):
        b = base.get(p, {}).get("sha256")
        n = sha256(new[p][1]) if p in new else None
        f = project / p
        c = sha256(f.read_bytes()) if f.is_file() else None
        if n is not None and c == n:
            state = "up-to-date"
        elif n is None:
            state = "removed-in-template" if c is not None else "up-to-date"
        elif b is None:
            state = "new-in-template" if c is None else "conflict"
        elif c is None:
            state = "deleted-in-project" if n == b else "conflict"
        elif c == b:
            state = "template-updated"
        elif n == b:
            state = "project-modified"
        else:
            state = "conflict"
        rows.append(
            {
                "path": p,
                "state": state,
                "source": new[p][0] if p in new else base[p].get("source"),
            }
        )
    return lock, rows


ACTION = {
    "template-updated": "safe to apply (project unchanged since last sync)",
    "new-in-template": "new file — apply to add",
    "project-modified": "keep project version (template unchanged)",
    "conflict": "both changed — review diff; apply --allow-conflict or accept",
    "removed-in-template": "template dropped it — apply --allow-delete or accept",
    "deleted-in-project": "project deleted it — nothing to do",
}


def cmd_status(a: argparse.Namespace) -> int:
    t = template_root(a.template)
    project = Path(a.project).expanduser().resolve()
    lock, rows = classify(project, t)
    if a.json:
        print(
            json.dumps(
                {
                    "project_template_version": lock["template_version"],
                    "template_version": template_version(t),
                    "files": rows,
                },
                indent=2,
            )
        )
        return 0
    print(f"Project: {project}")
    print(
        f"Template version: project synced at v{lock['template_version']} (commit {lock.get('template_commit')}); "
        f"current template v{template_version(t)} (commit {template_commit(t)})"
    )

    def semver(v: str) -> tuple[int, ...]:
        return tuple(int(x) for x in re.findall(r"\d+", v)[:3])

    if semver(template_version(t)) < semver(lock["template_version"]):
        print(
            "\nWARNING: the template is OLDER than the version this project was synced to. Pending changes "
            "would roll the project back. Check $AI_ENGINEERING_TEMPLATE points to the latest template; "
            "do not apply unless a rollback is intended."
        )
    changelog = t / "CHANGELOG.md"
    if changelog.exists() and semver(template_version(t)) > semver(
        lock["template_version"]
    ):
        print("\nCHANGELOG entries since project's version:")
        for line in changelog.read_text().splitlines():
            if line.startswith(f"## [{lock['template_version']}]"):
                break
            if line.startswith(("## [", "- ")):
                print("  " + line)
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    print("\nSummary: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for state in (
        "template-updated",
        "new-in-template",
        "conflict",
        "removed-in-template",
        "project-modified",
        "deleted-in-project",
    ):
        items = [r for r in rows if r["state"] == state]
        if items:
            print(f"\n{state.upper()} — {ACTION[state]}")
            for r in items:
                print(
                    f"  {r['path']}"
                    + (
                        f"  (from {r['source']})"
                        if r["source"] and r["source"] != r["path"]
                        else ""
                    )
                )
    return 0


def cmd_diff(a: argparse.Namespace) -> int:
    t = template_root(a.template)
    project = Path(a.project).expanduser().resolve()
    lock = load_lock(project)
    new = build_files(t, lock["variables"], lock.get("stacks", []))
    for p in a.files:
        cur = (
            (project / p).read_text(errors="replace").splitlines(keepends=True)
            if (project / p).is_file()
            else []
        )
        tpl = (
            new[p][1].decode("utf-8", errors="replace").splitlines(keepends=True)
            if p in new
            else []
        )
        sys.stdout.writelines(
            difflib.unified_diff(cur, tpl, f"project/{p}", f"template/{p}")
        )
    return 0


def cmd_apply(a: argparse.Namespace) -> int:
    t = template_root(a.template)
    project = Path(a.project).expanduser().resolve()
    lock, rows = classify(project, t)
    states = {r["path"]: r["state"] for r in rows}
    new = build_files(t, lock["variables"], lock.get("stacks", []))
    backup = (
        project
        / BACKUP_DIR
        / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    )
    applied = []
    for p in a.files:
        st = states.get(p)
        if st is None:
            die(f"{p}: not a template-managed file")
        if st in ("up-to-date", "deleted-in-project", "project-modified"):
            print(f"skip {p}: {st}")
            continue
        if st == "conflict" and not a.allow_conflict:
            die(
                f"{p}: conflict — inspect with `diff`, then use --allow-conflict to take the template version or `accept` to keep yours"
            )
        if st == "removed-in-template" and not a.allow_delete:
            die(
                f"{p}: removed in template — pass --allow-delete to delete it (a backup is kept)"
            )
        target = project / p
        if target.exists():
            (backup / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup / p)
        if st == "removed-in-template":
            target.unlink()
            lock["files"].pop(p, None)
        else:
            src, data, mode = new[p]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            os.chmod(target, mode)
            lock["files"][p] = {"source": src, "sha256": sha256(data)}
        applied.append(p)
    _finish(project, t, lock, applied, "applied", backup if backup.exists() else None)
    return 0


def cmd_accept(a: argparse.Namespace) -> int:
    t = template_root(a.template)
    project = Path(a.project).expanduser().resolve()
    lock, rows = classify(project, t)
    states = {r["path"]: r["state"] for r in rows}
    new = build_files(t, lock["variables"], lock.get("stacks", []))
    done = []
    for p in a.files:
        if p not in states:
            die(f"{p}: not a template-managed file")
        if p in new:
            lock["files"][p] = {"source": new[p][0], "sha256": sha256(new[p][1])}
        else:
            lock["files"].pop(p, None)
        done.append(p)
    _finish(project, t, lock, done, "accepted (project version kept)", None)
    return 0


def _finish(
    project: Path,
    t: Path,
    lock: dict,
    changed: list[str],
    verb: str,
    backup: Path | None,
) -> None:
    _, rows = classify(project, t, lock)
    pending = [
        r
        for r in rows
        if r["state"]
        in ("template-updated", "new-in-template", "conflict", "removed-in-template")
    ]
    if not pending:
        lock["template_version"] = template_version(t)
        lock["template_commit"] = template_commit(t)
    lock["synced_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    (project / LOCK).write_text(json.dumps(lock, indent=2) + "\n")
    print(
        f"{verb}: {len(changed)} file(s)"
        + (f"; backups in {backup.relative_to(project)}" if backup else "")
    )
    print(
        f"pending template changes: {len(pending)}"
        + ("" if pending else f" — project now at template v{lock['template_version']}")
    )


# ----------------------------------------------------------------------------- verification
def frontmatter(path: Path) -> dict | None:
    text = path.read_text()
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    data: dict = {}
    key = None
    for line in text[4:end].splitlines():
        if re.match(r"^[A-Za-z][\w-]*:", line):
            key, _, val = line.partition(":")
            data[key.strip()] = val.strip().strip('"')
        elif key and line.strip().startswith("- "):
            data[key] = (data[key] + "," if data[key] else "") + line.strip()[2:].strip(
                '"'
            )
    return data


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.passes = 0

    def check(self, ok: bool, msg: str) -> None:
        if ok:
            self.passes += 1
        else:
            self.errors.append(msg)


def verify_settings(root: Path, r: Report) -> None:
    f = root / ".claude" / "settings.json"
    r.check(f.exists(), ".claude/settings.json missing")
    if not f.exists():
        return
    try:
        s = json.loads(f.read_text())
    except json.JSONDecodeError as e:
        r.check(False, f".claude/settings.json invalid JSON: {e}")
        return
    r.check(
        isinstance(s.get("permissions", {}).get("deny"), list),
        "settings: permissions.deny missing",
    )
    for event, groups in s.get("hooks", {}).items():
        for g in groups:
            for h in g.get("hooks", []):
                m = re.search(
                    r"\$\{?CLAUDE_PROJECT_DIR\}?/([^\"' ]+)", h.get("command", "")
                )
                if m:
                    script = root / m.group(1)
                    r.check(script.exists(), f"hook {event}: {m.group(1)} missing")
                    r.check(
                        os.access(script, os.X_OK),
                        f"hook {event}: {m.group(1)} not executable",
                    )


def verify_common(root: Path, r: Report) -> None:
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if not p.is_file() or set(rel.parts) & {
            ".git",
            "node_modules",
            ".verification",
            BACKUP_DIR,
            "__pycache__",
        }:
            continue
        if p.suffix == ".json":
            try:
                json.loads(p.read_text())
                r.check(True, "")
            except json.JSONDecodeError as e:
                r.check(False, f"{rel}: invalid JSON ({e})")
        elif p.suffix == ".py":
            try:
                compile(p.read_text(), str(p), "exec")
                r.check(True, "")
            except SyntaxError as e:
                r.check(False, f"{rel}: python syntax error line {e.lineno}: {e.msg}")
        elif p.suffix == ".sh":
            ok = (
                subprocess.run(["bash", "-n", str(p)], capture_output=True).returncode
                == 0
            )
            r.check(ok, f"{rel}: bash syntax error")
            r.check(os.access(p, os.X_OK), f"{rel}: not executable")
    # secret scan over everything
    sys.path.insert(0, str(root / "scripts" / "claude-hooks" / "lib"))
    from common import find_secrets  # type: ignore

    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if not p.is_file() or set(rel.parts) & {
            ".git",
            "node_modules",
            ".verification",
            "__pycache__",
        }:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for n, name in find_secrets(text):
            r.check(False, f"{rel}:{n}: possible secret ({name})")
    # hook unit tests
    tests = root / "scripts" / "claude-hooks" / "tests" / "test_hooks.py"
    if tests.exists():
        p = subprocess.run(
            [sys.executable, str(tests)], capture_output=True, text=True, cwd=root
        )
        r.check(
            p.returncode == 0, "hook tests failed:\n" + (p.stdout + p.stderr)[-2000:]
        )


def verify_template(t: Path, r: Report) -> None:
    v = template_version(t)
    r.check(
        bool(re.fullmatch(r"\d+\.\d+\.\d+", v)), f"TEMPLATE_VERSION '{v}' is not semver"
    )
    r.check(
        f"## [{v}]" in (t / "CHANGELOG.md").read_text(),
        f"CHANGELOG.md has no entry for {v}",
    )
    for name in (
        "prd",
        "hld",
        "lld",
        "adr",
        "database-design",
        "api-specification",
        "sequence-diagram",
        "deployment-architecture",
        "threat-model",
        "test-strategy",
        "performance-test-plan",
        "sli-slo",
        "production-readiness-checklist",
        "incident-runbook",
    ):
        r.check(
            (t / "docs/templates" / f"{name}.md").exists(),
            f"docs/templates/{name}.md missing",
        )
    skills = sorted((t / "global/skills").glob("*/SKILL.md"))
    r.check(len(skills) >= 11, f"expected ≥11 global skills, found {len(skills)}")
    for s in skills:
        fm = frontmatter(s)
        rel = s.relative_to(t)
        r.check(fm is not None, f"{rel}: missing/invalid frontmatter")
        if fm is None:
            continue
        r.check(
            fm.get("name") == s.parent.name,
            f"{rel}: name '{fm.get('name')}' must equal directory '{s.parent.name}'",
        )
        desc = fm.get("description", "")
        r.check(
            20 <= len(desc) <= 1536,
            f"{rel}: description length {len(desc)} outside 20..1536",
        )
        r.check(len(s.read_text().splitlines()) <= 500, f"{rel}: over 500 lines")
        body = s.read_text()
        refs = set(re.findall(r"`(references/[\w./-]+)`", body)) | set(
            re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+)", body)
        )
        for ref in refs:
            r.check((s.parent / ref).exists(), f"{rel}: referenced {ref} missing")
    agents = sorted((t / "global/agents").glob("*.md"))
    r.check(len(agents) >= 5, f"expected ≥5 agents, found {len(agents)}")
    for ag in agents:
        fm = frontmatter(ag) or {}
        rel = ag.relative_to(t)
        r.check(fm.get("name") == ag.stem, f"{rel}: name must equal file stem")
        r.check(bool(fm.get("description")), f"{rel}: description missing")
        r.check(bool(fm.get("tools")), f"{rel}: tools must be explicit")
        if "reviewer" in ag.stem:
            r.check(
                not re.search(r"\b(Write|Edit|NotebookEdit)\b", fm.get("tools", "")),
                f"{rel}: reviewers must be read-only",
            )
    for rule in (t / ".claude/rules").glob("*.md"):
        fm = frontmatter(rule)
        if fm is not None:
            r.check(
                set(fm) <= {"paths"},
                f"{rule.relative_to(t)}: only 'paths' frontmatter is supported",
            )
    required = [
        "## Problem statement",
        "## Functional requirements",
        "## Non-functional requirements",
        "## Expected architecture deliverables",
        "## Capacity estimation requirements",
        "## Security requirements",
        "## Reliability scenarios",
        "## Performance expectations",
        "## Evaluation criteria",
    ]
    scenarios = sorted((t / "evals/architecture-evals").glob("0*.md"))
    r.check(len(scenarios) >= 5, "expected 5 architecture eval scenarios")
    for sc in scenarios:
        text = sc.read_text()
        for h in required:
            r.check(h in text, f"{sc.relative_to(t)}: missing section '{h}'")
    for pat in load_excludes(t):
        r.check(not pat.startswith("/"), f".template-exclude: '{pat}' must be relative")
    exp_idx = t / "global" / "experience" / "index.json"
    r.check(exp_idx.exists(), "global/experience/index.json missing")
    if exp_idx.exists():
        try:
            idx = json.loads(exp_idx.read_text())
        except json.JSONDecodeError as e:
            r.check(False, f"global/experience/index.json invalid JSON: {e}")
            idx = {}
        for entry in idx.get("entries", []):
            rel = entry.get("path")
            if rel:
                r.check(
                    (t / "global" / "experience" / rel).exists(),
                    f"experience index path missing: {rel}",
                )
    r.check(
        (t / "evals" / "workflow-evals" / "README.md").exists(),
        "evals/workflow-evals/README.md missing",
    )
    eng_tests = t / "scripts" / "engineering" / "tests" / "test_engineering.py"
    if eng_tests.exists():
        p = subprocess.run(
            [sys.executable, str(eng_tests)], capture_output=True, text=True, cwd=t
        )
        r.check(
            p.returncode == 0,
            "engineering tests failed:\n" + (p.stdout + p.stderr)[-2000:],
        )
    for eng_json in (
        "docs/engineering/project-state.json",
        "docs/engineering/decisions.json",
        "docs/engineering/artifact-dependencies.json",
    ):
        r.check((t / eng_json).exists(), f"{eng_json} missing")


def verify_project(p: Path, r: Report, t: Path | None = None) -> None:
    r.check((p / LOCK).exists(), f"{LOCK} missing")
    if (p / "docs" / "engineering" / "project-state.json").exists():
        cli = p / "scripts" / "engineering" / "cli.py"
        if cli.exists():
            tpl = t or template_root(None)
            validate_cmd = [sys.executable, str(cli)]
            if tpl.resolve() != p.resolve():
                validate_cmd.extend(["--template", str(tpl)])
            validate_cmd.extend(["validate", "--project", str(p), "--target", "all"])
            proc = subprocess.run(
                validate_cmd,
                capture_output=True,
                text=True,
                cwd=p,
                env={**os.environ, "AI_ENGINEERING_TEMPLATE": str(tpl)},
            )
            r.check(
                proc.returncode == 0,
                "engineering state validation failed:\n"
                + (proc.stdout + proc.stderr)[-1500:],
            )
    if (p / LOCK).exists():
        lock = json.loads((p / LOCK).read_text())
        r.check(bool(lock.get("files")), "lock has no files")
    claude_md = (p / "CLAUDE.md").read_text() if (p / "CLAUDE.md").exists() else ""
    r.check(bool(claude_md), "CLAUDE.md missing")
    r.check(
        "template-only:start" not in claude_md,
        "CLAUDE.md still contains template-only block",
    )
    for f in p.rglob("*.md"):
        if ".git" in f.parts or "docs" in f.relative_to(p).parts[:1]:
            continue
        r.check(
            not PLACEHOLDER_RE.search(f.read_text(errors="replace")),
            f"{f.relative_to(p)}: unrendered placeholder",
        )
    for forbidden in ("global", "evals", "scripts/template", "TEMPLATE_VERSION"):
        r.check(
            not (p / forbidden).exists(),
            f"template-only path '{forbidden}' present in project",
        )


def cmd_verify(a: argparse.Namespace) -> int:
    r = Report()
    if a.project:
        root = Path(a.project).expanduser().resolve()
        tpl = template_root(a.template)
        verify_settings(root, r)
        verify_common(root, r)
        verify_project(root, r, t=tpl)
    else:
        root = template_root(a.template)
        verify_settings(root, r)
        verify_common(root, r)
        verify_template(root, r)
    label = "project" if a.project else "template"
    if r.errors:
        print(
            f"{label} verification FAILED: {len(r.errors)} problem(s), {r.passes} checks passed"
        )
        for e in r.errors:
            print(f"  ✗ {e}")
        return 1
    print(f"{label} verification PASSED: {r.passes} checks ({root})")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--template",
        help="template directory (default: $AI_ENGINEERING_TEMPLATE or this repo)",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("dest")
    p.add_argument("--name", required=True)
    p.add_argument("--stack", default="none")
    p.add_argument("--no-git", action="store_true")
    p = sub.add_parser("adopt")
    p.add_argument("dir")
    p.add_argument("--name", required=True)
    p.add_argument("--stack", default="none")
    p.add_argument("--yes", action="store_true")
    p = sub.add_parser("status")
    p.add_argument("--project", required=True)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("diff")
    p.add_argument("--project", required=True)
    p.add_argument("files", nargs="+")
    p = sub.add_parser("apply")
    p.add_argument("--project", required=True)
    p.add_argument("files", nargs="+")
    p.add_argument("--allow-conflict", action="store_true")
    p.add_argument("--allow-delete", action="store_true")
    p = sub.add_parser("accept")
    p.add_argument("--project", required=True)
    p.add_argument("files", nargs="+")
    p = sub.add_parser("verify")
    p.add_argument("--project")
    a = ap.parse_args(argv)
    return {
        "init": cmd_init,
        "adopt": cmd_adopt,
        "status": cmd_status,
        "diff": cmd_diff,
        "apply": cmd_apply,
        "accept": cmd_accept,
        "verify": cmd_verify,
    }[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
