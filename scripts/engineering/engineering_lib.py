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
    _, _, graph_errors = _artifact_registry(root)
    errors.extend(graph_errors)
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


def transition_preconditions(root: Path, target: str) -> list[str]:
    """Mandatory checks --force cannot bypass."""
    errors: list[str] = []
    eng = _eng(root)
    state_path = eng / "project-state.json"
    baseline_path = root / "docs" / "architecture" / "baseline" / "baseline.json"
    if not state_path.exists():
        return ["project-state.json missing"]
    state = load_json(state_path)
    baseline = load_json(baseline_path) if baseline_path.exists() else {}
    bv = state.get("architectureBaselineVersion")
    bl_st = baseline.get("status")

    if target == "ARCHITECTURE_APPROVED":
        if bl_st != "approved":
            errors.append(
                "ARCHITECTURE_APPROVED requires approved baseline "
                "(run: cli.py approve-baseline --approver <human>)"
            )
        if not bv:
            errors.append(
                "ARCHITECTURE_APPROVED requires architectureBaselineVersion in project-state"
            )

    if target == "IMPLEMENTATION":
        if not bv:
            errors.append("IMPLEMENTATION requires architectureBaselineVersion")
        if bl_st != "approved":
            errors.append("IMPLEMENTATION requires baseline.json status approved")

    if target == "COMPLETE":
        exempt = state.get("completionExemption")
        ready = state.get("readinessCriteriaMet") is True
        phase = state.get("lifecycle", {}).get("phase")
        if not ready:
            if not (
                isinstance(exempt, dict)
                and exempt.get("authorizedBy")
                and exempt.get("reason")
            ):
                errors.append(
                    "COMPLETE requires readinessCriteriaMet=true or completionExemption "
                    "with authorizedBy and reason"
                )
        if (
            phase not in ("PRODUCTION_READINESS", "VERIFICATION", "COMPLETE")
            and not ready
        ):
            if not exempt:
                errors.append(
                    "COMPLETE usually follows PRODUCTION_READINESS (or document completionExemption)"
                )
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
        errors.extend(validate_experience_index(template))
    return errors


EXPERIENCE_STATUS = frozenset({"PROPOSED", "VERIFIED", "PROJECT_SPECIFIC", "REJECTED"})
EVIDENCE_CLASS = frozenset(
    {
        "established_pattern",
        "context_dependent",
        "threshold_requires_validation",
        "reproducible_evidence",
    }
)


def validate_experience_index(template: Path) -> list[str]:
    errors: list[str] = []
    idx_path = template / "global" / "experience" / "index.json"
    if not idx_path.exists():
        errors.append("template: global/experience/index.json missing")
        return errors
    try:
        idx = load_json(idx_path)
    except json.JSONDecodeError as e:
        return [f"experience index invalid JSON: {e}"]
    if idx.get("schemaVersion") != 1:
        errors.append("experience index: schemaVersion must be 1")
    seen: set[str] = set()
    for entry in idx.get("entries", []):
        eid = entry.get("id")
        if not eid:
            errors.append("experience entry missing id")
            continue
        if eid in seen:
            errors.append(f"experience duplicate id {eid}")
        seen.add(eid)
        st = entry.get("validationStatus")
        if st not in EXPERIENCE_STATUS:
            errors.append(f"experience {eid}: invalid validationStatus {st!r}")
        ec = entry.get("evidenceClass")
        if st == "VERIFIED" and ec not in EVIDENCE_CLASS:
            errors.append(f"experience {eid}: VERIFIED requires evidenceClass")
        path = entry.get("path")
        if not path:
            errors.append(f"experience {eid}: missing path")
        elif not (template / "global" / "experience" / path).exists():
            errors.append(f"experience {eid}: file missing at {path}")
        tags = entry.get("tags")
        if not isinstance(tags, list) or not tags:
            errors.append(f"experience {eid}: tags must be a non-empty array")
        elif any(not isinstance(t, str) or not t.strip() for t in tags):
            errors.append(f"experience {eid}: invalid tag entry")
    return errors


def validate_phase_transition(
    root: Path,
    current: str,
    target: str,
    *,
    force: bool,
) -> str | None:
    if current not in PHASE_ORDER or target not in PHASE_ORDER:
        return "unknown phase"
    if current == target:
        return "already in target phase"
    ci, ti = PHASE_ORDER.index(current), PHASE_ORDER.index(target)
    if ti < ci:
        return "backward transitions are not allowed"
    allowed = target in VALID_TRANSITIONS.get(current, set())
    if not allowed and not (force and ti > ci):
        return f"invalid transition {current} -> {target} (use --force to skip optional phases only)"
    pre = transition_preconditions(root, target)
    if pre:
        return "mandatory preconditions failed: " + "; ".join(pre)
    return None


def _artifact_registry(
    root: Path,
) -> tuple[dict[str, dict], dict[str, list[str]], list[str]]:
    """Returns (id->artifact, reverse-deps, errors)."""
    errors: list[str] = []
    reg = load_json(_eng(root) / "artifact-dependencies.json")
    arts_list = reg.get("artifacts", [])
    arts = {a["artifactId"]: a for a in arts_list if a.get("artifactId")}
    ids = set(arts)
    reverse: dict[str, list[str]] = {i: [] for i in ids}
    for a in arts_list:
        aid = a.get("artifactId")
        if not aid:
            continue
        for dep in a.get("dependencies", []):
            if dep not in ids:
                errors.append(f"artifact {aid}: unknown dependency {dep}")
            else:
                reverse.setdefault(dep, []).append(aid)

    color = dict.fromkeys(ids, 0)  # 0=unseen, 1=stack, 2=done

    def visit(n: str) -> None:
        color[n] = 1
        for dep in arts[n].get("dependencies", []):
            if dep not in ids:
                continue
            if color[dep] == 1:
                errors.append(f"dependency cycle detected: {n} -> {dep}")
            elif color[dep] == 0:
                visit(dep)
        color[n] = 2

    for aid in ids:
        if color[aid] == 0:
            visit(aid)
    return arts, reverse, errors


def analyze_impact(
    root: Path,
    artifact_id: str,
    *,
    upstream_id: str | None,
) -> tuple[list[dict[str, str]], list[str]]:
    """
    Analyze downstream impact when ``upstream_id`` (or ``artifact_id``) version changed.
    Returns (report rows, graph errors e.g. cycles).
    """
    arts, reverse, graph_errors = _artifact_registry(root)
    if graph_errors:
        return (
            [
                {
                    "artifactId": artifact_id,
                    "path": "",
                    "classification": "REQUIRES_HUMAN_DECISION",
                    "reason": graph_errors[0],
                }
            ],
            graph_errors,
        )

    if artifact_id not in arts:
        return (
            [
                {
                    "artifactId": artifact_id,
                    "path": "",
                    "classification": "REQUIRES_HUMAN_DECISION",
                    "reason": "unknown artifact",
                }
            ],
            [],
        )

    changed = upstream_id or artifact_id
    if changed not in arts:
        return [], [f"upstream artifact {changed!r} not in registry"]

    changed_art = arts[changed]
    changed_ver = str(changed_art.get("version", ""))

    report: list[dict[str, str]] = []
    seen: set[str] = set()

    def classify_dependent(dep_id: str, direct_upstream: str) -> None:
        if dep_id in seen:
            return
        seen.add(dep_id)
        art = arts[dep_id]
        up_ver = art.get("upstreamVersions") or {}
        recorded = up_ver.get(direct_upstream)
        upstream_ver = str(arts[direct_upstream].get("version", ""))
        status = art.get("status", "draft")

        if status == "stale":
            cls, reason = "STALE", "artifact already marked stale"
        elif recorded is not None and str(recorded) != upstream_ver:
            cls = "REQUIRES_UPDATE"
            reason = f"recorded {direct_upstream} version {recorded} != current {upstream_ver}"
        else:
            cls = "NEEDS_REVIEW"
            reason = f"depends on changed artifact {changed} (via {direct_upstream})"

        report.append(
            {
                "artifactId": dep_id,
                "path": art.get("path", ""),
                "classification": cls,
                "reason": reason,
            }
        )
        for child in reverse.get(dep_id, []):
            classify_dependent(child, dep_id)

    for dependent in reverse.get(changed, []):
        classify_dependent(dependent, changed)

    if not report:
        focus = arts[artifact_id]
        report.append(
            {
                "artifactId": artifact_id,
                "path": focus.get("path", ""),
                "classification": "UNAFFECTED",
                "reason": f"no downstream dependents of changed artifact {changed}",
            }
        )
    return report, graph_errors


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
