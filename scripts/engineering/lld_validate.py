"""LLD structured-metadata validation against architecture baseline."""

from __future__ import annotations

import json
from pathlib import Path


def _is_lld_markdown(path: Path) -> bool:
    """Documented LLD locations under docs/architecture.

    ``lld.md``, ``lld-<component>.md``, ``<component>-lld.md``, including files in
    subdirectories such as ``docs/architecture/lld/``.
    """
    if path.suffix.lower() != ".md":
        return False
    if "baseline" in path.parts:
        return False
    stem = path.name[:-3].lower()
    return stem == "lld" or stem.startswith("lld-") or stem.endswith("-lld")


def parse_lld_metadata(text: str) -> tuple[dict | None, str | None]:
    """Parse JSON object in YAML-style frontmatter. Does not read prose body."""
    if not text.startswith("---\n"):
        return None, "missing frontmatter (expected ---\\n{json}\\n---)"
    end = text.find("\n---", 4)
    if end == -1:
        return None, "unterminated frontmatter"
    block = text[4:end].strip()
    try:
        meta = json.loads(block)
    except json.JSONDecodeError as e:
        return None, f"frontmatter is not valid JSON ({e})"
    if not isinstance(meta, dict):
        return None, "frontmatter must be a JSON object"
    return meta, None


def discover_lld_files(root: Path) -> list[Path]:
    arch = root / "docs" / "architecture"
    if not arch.is_dir():
        return []
    return sorted(path for path in arch.rglob("*.md") if _is_lld_markdown(path))


def validate_lld_file(
    path: Path,
    *,
    baseline: dict,
    rel: str,
    state_baseline_version: str | None,
) -> list[str]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    meta, perr = parse_lld_metadata(text)
    if perr:
        return [f"lld {rel}: {perr}"]
    assert meta is not None
    cid = meta.get("componentId")
    bver = meta.get("baselineVersion")
    owns = meta.get("ownsEntities")
    if not cid or not isinstance(cid, str):
        errors.append(f"lld {rel}: componentId required (string)")
    if not bver or not isinstance(bver, str):
        errors.append(f"lld {rel}: baselineVersion required (string)")
    if owns is None:
        errors.append(f"lld {rel}: ownsEntities required (array, may be empty)")
    elif not isinstance(owns, list):
        errors.append(f"lld {rel}: ownsEntities must be an array")
    else:
        for ent in owns:
            if not isinstance(ent, str):
                errors.append(f"lld {rel}: ownsEntities entries must be strings")
    if errors:
        return errors

    bl_ver = str(baseline.get("version", ""))
    if bver != bl_ver:
        errors.append(
            f"lld {rel}: baselineVersion {bver!r} != baseline.json version {bl_ver!r}"
        )
    if (
        state_baseline_version
        and bver != state_baseline_version
        and baseline.get("status") == "approved"
    ):
        errors.append(
            f"lld {rel}: baselineVersion {bver!r} != project-state architectureBaselineVersion {state_baseline_version!r}"
        )

    comp_ids = {
        c.get("componentId")
        for c in baseline.get("components", [])
        if c.get("componentId")
    }
    if cid not in comp_ids:
        errors.append(
            f"lld {rel}: unknown componentId {cid!r} (not in baseline components)"
        )

    baseline_owners = {
        o.get("entity"): o.get("ownerComponentId")
        for o in baseline.get("dataOwnership", [])
        if o.get("entity")
    }
    for entity in owns or []:
        if not isinstance(entity, str):
            continue
        expected = baseline_owners.get(entity)
        if expected is None:
            errors.append(
                f"lld {rel}: entity {entity!r} not declared in baseline dataOwnership"
            )
        elif expected != cid:
            errors.append(
                f"lld {rel}: ownership conflict for entity {entity!r} "
                f"(lld claims owner {cid!r}, baseline owner {expected!r})"
            )
    return errors


def validate_lld(root: Path, *, require_files: bool = True) -> list[str]:
    baseline_path = root / "docs" / "architecture" / "baseline" / "baseline.json"
    if not baseline_path.exists():
        return ["baseline.json missing (required for --target lld)"]
    baseline = json.loads(baseline_path.read_text())
    state_path = root / "docs" / "engineering" / "project-state.json"
    state_bv = None
    if state_path.exists():
        state_bv = json.loads(state_path.read_text()).get("architectureBaselineVersion")

    files = discover_lld_files(root)
    if not files:
        if require_files:
            return [
                "no LLD files found under docs/architecture/ "
                "(lld.md, lld-<component>.md, <component>-lld.md, or docs/architecture/lld/)"
            ]
        return []

    errors: list[str] = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        errors.extend(
            validate_lld_file(
                path,
                baseline=baseline,
                rel=rel,
                state_baseline_version=state_bv,
            )
        )
    return errors
