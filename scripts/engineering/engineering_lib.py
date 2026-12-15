"""Core engineering state logic (stdlib only)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PHASE_ORDER = [
    "DISCOVERY",
    "REQUIREMENTS_DRAFT",
    "ARCHITECTURE_DRAFT",
    "INTERNAL_REVIEW",
    "HUMAN_DECISION_REQUIRED",
    "ARCHITECTURE_APPROVED",
    "COMPONENT_DESIGN",
    "IMPLEMENTATION",
    "VERIFICATION",
    "PRODUCTION_READINESS",
    "COMPLETE",
]

# Adjacent transitions; skip-forward allowed with --force if target index > current
VALID_TRANSITIONS: dict[str, set[str]] = {
    p: {PHASE_ORDER[i + 1]} if i + 1 < len(PHASE_ORDER) else set()
    for i, p in enumerate(PHASE_ORDER)
}
VALID_TRANSITIONS["HUMAN_DECISION_REQUIRED"].add("ARCHITECTURE_DRAFT")
VALID_TRANSITIONS["INTERNAL_REVIEW"].add("HUMAN_DECISION_REQUIRED")

DECISION_AUTHORITY = {
    "AUTONOMOUS",
    "RECOMMENDATION",
    "HUMAN_APPROVAL_REQUIRED",
    "EXPLICIT_OPERATION_APPROVAL",
}
ASSUMPTION_STATUS = {"open", "verified", "rejected", "superseded"}
FINDING_SEVERITY = {"critical", "high", "medium", "low", "informational"}
FINDING_STATUS = {"open", "remediated", "accepted", "deferred", "wont_fix"}
ARTIFACT_STATUS = {"draft", "review", "approved", "stale", "superseded"}
IMPACT_CLASS = {
    "NEEDS_REVIEW",
    "STALE",
    "REQUIRES_UPDATE",
    "UNAFFECTED",
    "REQUIRES_HUMAN_DECISION",
}

ID_RE = re.compile(r"^[A-Z][A-Z0-9-]*-\d+$")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text())


def _eng(root: Path) -> Path:
    return root / "docs" / "engineering"


def _check_ids(
    items: list[dict], field: str, errors: list[str], prefix: str
) -> set[str]:
    seen: set[str] = set()
    for it in items:
        iid = it.get(field)
        if not iid:
            errors.append(f"{prefix}: missing {field}")
            continue
        if iid in seen:
            errors.append(f"{prefix}: duplicate {field} {iid}")
        seen.add(iid)
        if field.endswith("Id") or field in ("id",):
            if not ID_RE.match(iid) and not iid.startswith("ACTION-"):
                errors.append(f"{prefix}: id '{iid}' should match ID-123 pattern")
    return seen


def validate_project_state(state: dict) -> list[str]:
    errors: list[str] = []
    if state.get("schemaVersion") != 1:
        errors.append("project-state: schemaVersion must be 1")
    phase = state.get("lifecycle", {}).get("phase")
    if phase not in PHASE_ORDER:
        errors.append(f"project-state: unknown phase {phase!r}")
    status = state.get("lifecycle", {}).get("status")
    if status not in ("not_started", "in_progress", "blocked", "complete"):
        errors.append(f"project-state: invalid lifecycle.status {status!r}")
    mr = state.get("reviewPolicy", {}).get("maxRemediationRounds")
    if not isinstance(mr, int) or mr < 1:
        errors.append("project-state: reviewPolicy.maxRemediationRounds must be >= 1")
    for act in state.get("nextActions", []):
        if not act.get("id") or not act.get("description"):
            errors.append("project-state: nextActions entry missing id or description")
    return errors


def validate_decisions_assumptions(root: Path) -> list[str]:
    errors: list[str] = []
    dec = load_json(_eng(root) / "decisions.json")
    asm = load_json(_eng(root) / "assumptions.json")
    if dec.get("schemaVersion") != 1:
        errors.append("decisions.json: schemaVersion must be 1")
    if asm.get("schemaVersion") != 1:
        errors.append("assumptions.json: schemaVersion must be 1")
    dec_ids = _check_ids(dec.get("decisions", []), "decisionId", errors, "decision")
    _check_ids(asm.get("assumptions", []), "assumptionId", errors, "assumption")
    for d in dec.get("decisions", []):
        auth = d.get("authority")
        if auth and auth not in DECISION_AUTHORITY:
            errors.append(f"decision {d.get('decisionId')}: invalid authority {auth!r}")
        st = d.get("status")
        if st and st not in (
            "proposed",
            "accepted",
            "rejected",
            "superseded",
            "deferred",
        ):
            errors.append(f"decision {d.get('decisionId')}: invalid status {st!r}")
    for a in asm.get("assumptions", []):
        st = a.get("status")
        if st and st not in ASSUMPTION_STATUS:
            errors.append(f"assumption {a.get('assumptionId')}: invalid status {st!r}")
        if a.get("humanApprovalRequired") and a.get("status") == "open":
            if a.get("assumptionId") and f"ASM-{a['assumptionId'].split('-')[-1]}":
                pass
    # cross-ref outstanding decisions
    state = load_json(_eng(root) / "project-state.json")
    for oid in state.get("outstandingHumanDecisions", []):
        if oid.startswith("DEC-") and oid not in dec_ids:
            errors.append(
                f"project-state: outstandingHumanDecisions references unknown {oid}"
            )
    return errors


def validate_artifacts(root: Path) -> list[str]:
    errors: list[str] = []
    reg = load_json(_eng(root) / "artifact-dependencies.json")
    if reg.get("schemaVersion") != 1:
        errors.append("artifact-dependencies.json: schemaVersion must be 1")
    arts = reg.get("artifacts", [])
    ids = {a.get("artifactId") for a in arts if a.get("artifactId")}
    artifact_ids: set[str] = set()
    for a in arts:
        aid = a.get("artifactId")
        if not aid:
            errors.append("artifact: missing artifactId")
            continue
        if aid in artifact_ids:
            errors.append(f"artifact: duplicate artifactId {aid}")
        artifact_ids.add(aid)
        st = a.get("status")
        if st and st not in ARTIFACT_STATUS:
            errors.append(f"artifact {aid}: invalid status {st!r}")
    for a in arts:
        for dep in a.get("dependencies", []):
            if dep not in ids:
                errors.append(
                    f"artifact {a.get('artifactId')}: broken dependency {dep}"
                )
    state = load_json(_eng(root) / "project-state.json")
    bv = state.get("architectureBaselineVersion")
    for a in arts:
        abv = a.get("baselineVersion")
        if bv and abv and abv != bv and a.get("status") == "approved":
            errors.append(
                f"artifact {a.get('artifactId')}: approved but baselineVersion {abv} != state {bv}"
            )
    return errors


def validate_baseline(root: Path) -> list[str]:
    errors: list[str] = []
    path = root / "docs" / "architecture" / "baseline" / "baseline.json"
    if not path.exists():
        errors.append("baseline.json missing")
        return errors
    bl = load_json(path)
    if bl.get("schemaVersion") != 1:
        errors.append("baseline: schemaVersion must be 1")
    comp_ids: set[str] = set()
    for c in bl.get("components", []):
        cid = c.get("componentId")
        if not cid:
            errors.append("baseline: component missing componentId")
            continue
        if cid in comp_ids:
            errors.append(f"baseline: duplicate componentId {cid}")
        comp_ids.add(cid)
    for own in bl.get("dataOwnership", []):
        ent = own.get("entity")
        owner = own.get("ownerComponentId")
        if owner and owner not in comp_ids and bl.get("components"):
            errors.append(
                f"baseline: dataOwnership {ent!r} owner {owner} not in components"
            )
    state = load_json(_eng(root) / "project-state.json")
    sv = state.get("architectureBaselineVersion")
    if sv and bl.get("status") == "approved" and bl.get("version") != sv:
        errors.append(
            f"baseline: approved version {bl.get('version')} != project-state architectureBaselineVersion {sv}"
        )
    return errors


def validate_findings(root: Path) -> list[str]:
    errors: list[str] = []
    data = load_json(_eng(root) / "findings.json")
    if data.get("schemaVersion") != 1:
        errors.append("findings.json: schemaVersion must be 1")
    ids: set[str] = set()
    for f in data.get("findings", []):
        fid = f.get("findingId")
        if not fid:
            errors.append("finding: missing findingId")
            continue
        if fid in ids:
            errors.append(f"finding: duplicate {fid}")
        ids.add(fid)
        sev = f.get("severity")
        if sev and sev not in FINDING_SEVERITY:
            errors.append(f"finding {fid}: invalid severity {sev!r}")
        st = f.get("remediationStatus")
        if st and st not in FINDING_STATUS:
            errors.append(f"finding {fid}: invalid remediationStatus {st!r}")
    state = load_json(_eng(root) / "project-state.json")
    if state.get("remediationRound", 0) > state.get("reviewPolicy", {}).get(
        "maxRemediationRounds", 3
    ):
        errors.append("project-state: remediationRound exceeds maxRemediationRounds")
    return errors


def validate_all(root: Path, template: Path | None) -> list[str]:
    errors: list[str] = []
    eng = _eng(root)
    for name in (
        "project-state.json",
        "decisions.json",
        "assumptions.json",
        "artifact-dependencies.json",
        "findings.json",
    ):
        p = eng / name
        if not p.exists():
            errors.append(f"missing {p.relative_to(root)}")
            continue
        try:
            json.loads(p.read_text())
        except json.JSONDecodeError as e:
            errors.append(f"{name}: invalid JSON ({e})")
    if errors:
        return errors
    errors.extend(validate_project_state(load_json(eng / "project-state.json")))
    errors.extend(validate_decisions_assumptions(root))
    errors.extend(validate_artifacts(root))
    errors.extend(validate_findings(root))
    errors.extend(validate_baseline(root))
    if template:
        idx = template / "global" / "experience" / "index.json"
        if not idx.exists():
            errors.append("template: global/experience/index.json missing")
    return errors


def validate_phase_transition(current: str, target: str, *, force: bool) -> str | None:
    if current not in PHASE_ORDER or target not in PHASE_ORDER:
        return "unknown phase"
    if current == target:
        return "already in target phase"
    ci, ti = PHASE_ORDER.index(current), PHASE_ORDER.index(target)
    if ti < ci:
        return "backward transitions are not allowed"
    if target in VALID_TRANSITIONS.get(current, set()):
        return None
    if force and ti > ci:
        return None
    return f"invalid transition {current} -> {target} (use --force to skip forward)"


def analyze_impact(
    root: Path, artifact_id: str, *, upstream_id: str | None
) -> list[dict[str, str]]:
    reg = load_json(_eng(root) / "artifact-dependencies.json")
    arts = {a["artifactId"]: a for a in reg.get("artifacts", []) if a.get("artifactId")}
    if artifact_id not in arts:
        return [
            {
                "artifactId": artifact_id,
                "path": "",
                "classification": "REQUIRES_HUMAN_DECISION",
                "reason": "unknown artifact",
            }
        ]
    start = upstream_id or artifact_id
    if start not in arts:
        return []
    upstream = arts[start]
    visited: set[str] = set()
    report: list[dict[str, str]] = []

    def walk(aid: str) -> None:
        for a in reg.get("artifacts", []):
            if aid in a.get("dependencies", []) and a.get("artifactId") not in visited:
                visited.add(a["artifactId"])
                up_ver = upstream.get("version")
                recorded = (a.get("upstreamVersions") or {}).get(start)
                if recorded and up_ver and recorded != up_ver:
                    cls = "REQUIRES_UPDATE"
                    reason = f"upstream {start} version {recorded} -> {up_ver}"
                elif a.get("status") == "approved":
                    cls = "NEEDS_REVIEW"
                    reason = f"approved artifact depends on changed {start}"
                else:
                    cls = "NEEDS_REVIEW"
                    reason = f"depends on {start}"
                if a.get("artifactId") == artifact_id:
                    cls = "REQUIRES_UPDATE"
                report.append(
                    {
                        "artifactId": a["artifactId"],
                        "path": a.get("path", ""),
                        "classification": cls,
                        "reason": reason,
                    }
                )
                walk(a["artifactId"])

    walk(start)
    if not report and artifact_id in arts:
        report.append(
            {
                "artifactId": artifact_id,
                "path": arts[artifact_id].get("path", ""),
                "classification": "UNAFFECTED",
                "reason": "no downstream dependents matched",
            }
        )
    return report


def search_experience(
    template: Path, *, tags: list[str], query: str
) -> list[dict[str, Any]]:
    idx_path = template / "global" / "experience" / "index.json"
    if not idx_path.exists():
        return []
    idx = load_json(idx_path)
    hits: list[dict[str, Any]] = []
    q = query.lower()
    for entry in idx.get("entries", []):
        etags = [t.lower() for t in entry.get("tags", [])]
        if tags and not any(t.lower() in etags for t in tags):
            continue
        if (
            q
            and q not in entry.get("title", "").lower()
            and q not in entry.get("summary", "").lower()
        ):
            if not any(q in t for t in etags):
                continue
        hits.append(entry)
    return hits
