"""Core engineering state logic (stdlib only)."""

from __future__ import annotations

import hashlib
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

# mandatory: never skipped. conditional: skipped only when the phase is not required
# for this project, and only with --force plus an explicit reason.
PHASE_CLASS = {
    "DISCOVERY": "mandatory",
    "REQUIREMENTS_DRAFT": "mandatory",
    "ARCHITECTURE_DRAFT": "mandatory",
    "INTERNAL_REVIEW": "mandatory",
    "HUMAN_DECISION_REQUIRED": "conditional",
    "ARCHITECTURE_APPROVED": "mandatory",
    "COMPONENT_DESIGN": "conditional",
    "IMPLEMENTATION": "mandatory",
    "VERIFICATION": "mandatory",
    "PRODUCTION_READINESS": "mandatory",
    "COMPLETE": "mandatory",
}

# Rework loop. Not a forward skip and not a way around approval.
REWORK_TRANSITIONS = {("HUMAN_DECISION_REQUIRED", "ARCHITECTURE_DRAFT")}

FORBIDDEN_HUMAN_NAMES = frozenset(
    {
        "",
        "ai",
        "claude",
        "assistant",
        "automated",
        "auto",
        "orchestrator",
        "engineering-orchestrator",
        "system",
        "agent",
        "bot",
    }
)


def validate_human_attestation_name(approver: str | None) -> str | None:
    """Validate an attested display name. This does not authenticate the person."""
    if approver is None or not str(approver).strip():
        return "approver identity is required (human name or account); cannot infer from AI"
    name = str(approver).strip()
    if name.lower() in FORBIDDEN_HUMAN_NAMES:
        return f"approver {name!r} is not authorized for baseline approval"
    if len(name) < 2:
        return "approver identity too short"
    return None


def approval_attestation_phrase(version: str, *, decision: str = "approve") -> str:
    verb = "APPROVE" if decision == "approve" else "REJECT"
    return f"{verb} BASELINE {version}"


def exemption_attestation_phrase(reviewer: str, version: str) -> str:
    return f"EXEMPT REVIEWER {reviewer} FOR BASELINE {version}"


# Phases that claim an approved architecture. Evidence is required here even if
# project-state.json was edited by hand. Earlier phases may omit the review.
APPROVED_EVIDENCE_PHASES = (
    "ARCHITECTURE_APPROVED",
    "COMPONENT_DESIGN",
    "IMPLEMENTATION",
    "VERIFICATION",
    "PRODUCTION_READINESS",
    "COMPLETE",
)

# Fields written by approve-baseline. They are approval metadata, not architecture
# design. Every other baseline field is design-bearing and is part of the
# architecture-design fingerprint, including fields added after v2.0.2.
APPROVAL_METADATA_FIELDS = frozenset(
    {
        "status",
        "approvedAt",
        "approvedBy",
        "approvalId",
        "approvalAttestation",
    }
)

BASELINE_REL = "docs/architecture/baseline/baseline.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def canonical_json(data: object) -> str:
    """Deterministic JSON. Key order and insignificant whitespace do not affect the digest."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def baseline_design_projection(baseline: dict) -> dict:
    """Architecture content of baseline.json, without approval-state metadata.

    Unknown keys are kept. Only ``APPROVAL_METADATA_FIELDS`` are removed, so a new
    design field changes the fingerprint and approving the baseline does not.
    """
    if not isinstance(baseline, dict):
        return {}
    return {
        key: value
        for key, value in baseline.items()
        if key not in APPROVAL_METADATA_FIELDS
    }


def baseline_design_sha256(baseline: dict) -> str:
    return sha256_hex(
        canonical_json(baseline_design_projection(baseline)).encode("utf-8")
    )


def _within_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return False
    return True


def safe_project_path(root: Path, rel: str) -> tuple[Path | None, str | None]:
    """Resolve a reviewer-supplied path. Rejects absolute paths, traversal, and escaping symlinks."""
    if not isinstance(rel, str) or not rel.strip():
        return None, "artifact path is empty"
    rel = rel.strip()
    if rel.startswith(("/", "~")) or "\\" in rel:
        return None, f"absolute or unsupported path rejected: {rel}"
    parts = Path(rel).parts
    if ".." in parts or Path(rel).is_absolute():
        return None, f"path traversal rejected: {rel}"
    candidate = root / rel
    if candidate.is_symlink():
        try:
            resolved = candidate.resolve()
        except OSError as exc:
            return None, f"symlink cannot be resolved for {rel} ({exc})"
        if not _within_root(resolved, root):
            return None, f"symlink escapes the project root: {rel}"
    if not candidate.exists():
        return None, f"reviewed artifact missing at {rel}"
    if not candidate.is_file():
        return None, f"reviewed artifact is not a file: {rel}"
    if not _within_root(candidate, root):
        return None, f"path escapes the project root: {rel}"
    return candidate, None


def fingerprint_path(root: Path, rel: str) -> tuple[str | None, str | None]:
    """SHA-256 of the artifact a reviewer actually assessed.

    ``baseline.json`` uses the architecture-design projection so approval metadata
    can change without invalidating the review. Other JSON files use canonical JSON.
    Markdown and other files use raw bytes. The stored digest is never trusted on
    its own; callers recompute this value.
    """
    path, err = safe_project_path(root, rel)
    if err or path is None:
        return None, err or f"reviewed artifact missing at {rel}"
    normalized = rel.strip().replace("\\", "/")
    try:
        if normalized == BASELINE_REL:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return None, f"{rel} must be a JSON object"
            return baseline_design_sha256(data), None
        if normalized.endswith(".json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            return sha256_hex(canonical_json(data).encode("utf-8")), None
        return sha256_hex(path.read_bytes()), None
    except json.JSONDecodeError as exc:
        return None, f"{rel} is malformed JSON ({exc})"
    except OSError as exc:
        return None, f"{rel} cannot be read ({exc})"


def render_approvals_document(before: str | None, row: str) -> str:
    if before is None:
        return (
            "# Engineering approvals\n\n"
            "Human attestation is not identity authentication. "
            "The CLI records the attested name and the exact confirmation phrase "
            "the operator supplied. It does not prove who typed it.\n\n"
            "| Date (UTC) | ID | Scope | Approver | Notes |\n"
            "|---|---|---|---|---|\n" + row
        )
    text = before if before.endswith("\n") else before + "\n"
    if row.strip() in text:
        return text
    return text + row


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
    for skipped in (state.get("lifecycle") or {}).get("skippedPhases") or []:
        if not isinstance(skipped, dict):
            errors.append("project-state: skippedPhases entries must be objects")
            continue
        phase_name = skipped.get("phase")
        reason = str(skipped.get("reason") or "").strip()
        if phase_name not in PHASE_ORDER or not reason:
            errors.append(
                "project-state: skippedPhases entries require phase and reason"
            )
            continue
        if PHASE_CLASS.get(phase_name) == "mandatory":
            errors.append(
                f"project-state: skippedPhases records mandatory phase {phase_name}"
            )
    evidence = state.get("verificationEvidence")
    if evidence is not None and not isinstance(evidence, dict):
        errors.append("project-state: verificationEvidence must be an object or null")
    exemption = state.get("completionExemption")
    if exemption is not None and not isinstance(exemption, dict):
        errors.append("project-state: completionExemption must be an object or null")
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


def _human_decision_stop_required(root: Path) -> bool:
    state = load_json(_eng(root) / "project-state.json")
    if state.get("outstandingHumanDecisions"):
        return True
    for decision in load_json(_eng(root) / "decisions.json").get("decisions") or []:
        if decision.get("authority") == "HUMAN_APPROVAL_REQUIRED" and decision.get(
            "status"
        ) in ("proposed", None, ""):
            return True
    for assumption in (
        load_json(_eng(root) / "assumptions.json").get("assumptions") or []
    ):
        if (
            assumption.get("humanApprovalRequired")
            and assumption.get("status") == "open"
        ):
            return True
    return False


def _component_design_required(root: Path) -> bool:
    state = load_json(_eng(root) / "project-state.json")
    if state.get("componentDesignRequired") is True:
        return True
    baseline_path = root / "docs" / "architecture" / "baseline" / "baseline.json"
    if not baseline_path.exists():
        return False
    baseline = load_json(baseline_path)
    scope = (
        baseline.get("reviewScope")
        if isinstance(baseline.get("reviewScope"), dict)
        else {}
    )
    return scope.get("exhaustiveLldRequired") is True


def _requirements_ready(root: Path, state: dict) -> bool:
    version = str(state.get("requirementsVersion") or "")
    if version not in ("", "0.0.0"):
        return True
    prd = root / "docs" / "product" / "PRD.md"
    return prd.is_file() and len(prd.read_text(encoding="utf-8").strip()) >= 80


def _approved_baseline_errors(root: Path, *, what: str) -> list[str]:
    errors: list[str] = []
    state = load_json(_eng(root) / "project-state.json")
    baseline_path = root / "docs" / "architecture" / "baseline" / "baseline.json"
    baseline = load_json(baseline_path) if baseline_path.exists() else {}
    version = state.get("architectureBaselineVersion")
    if baseline.get("status") != "approved":
        errors.append(f"{what} requires baseline.json status approved")
    if not version:
        errors.append(f"{what} requires architectureBaselineVersion in project-state")
    elif baseline.get("version") != version:
        errors.append(
            f"{what} requires baseline version {baseline.get('version')!r} "
            f"to match architectureBaselineVersion {version!r}"
        )
    if not str(baseline.get("approvedBy") or "").strip():
        errors.append(f"{what} requires an attested approvedBy on the baseline")
    return errors


def _verification_evidence_errors(root: Path, state: dict) -> list[str]:
    evidence = state.get("verificationEvidence")
    if not isinstance(evidence, dict):
        return [
            "PRODUCTION_READINESS requires verificationEvidence "
            "(missing verification tools or results are not a pass)"
        ]
    if evidence.get("status") != "pass":
        return [
            "verificationEvidence.status must be pass "
            f"(got {evidence.get('status')!r}; missing tools are not a pass)"
        ]
    command = evidence.get("command")
    log_path = evidence.get("logPath")
    if not isinstance(command, str) or not command.strip():
        return ["verificationEvidence.command is required"]
    if not isinstance(log_path, str) or not log_path.strip():
        return ["verificationEvidence.logPath is required"]
    log = root / log_path
    if not log.is_file() or not log.read_text(encoding="utf-8").strip():
        return [
            f"verificationEvidence.logPath {log_path!r} is missing or empty "
            "(do not invent a passing result)"
        ]
    return []


def transition_preconditions(root: Path, target: str) -> list[str]:
    """Evidence required to enter ``target``. --force cannot bypass these."""
    errors: list[str] = []
    state_path = _eng(root) / "project-state.json"
    if not state_path.exists():
        return ["project-state.json missing"]
    state = load_json(state_path)

    if target == "ARCHITECTURE_DRAFT" and not _requirements_ready(root, state):
        errors.append(
            "ARCHITECTURE_DRAFT requires a requirements draft "
            "(requirementsVersion above 0.0.0 or docs/product/PRD.md)"
        )

    if target == "INTERNAL_REVIEW":
        from architecture_review import hld_completeness_errors

        baseline_path = root / "docs" / "architecture" / "baseline" / "baseline.json"
        baseline = load_json(baseline_path) if baseline_path.exists() else {}
        errors.extend(hld_completeness_errors(root, baseline))

    if target in APPROVED_EVIDENCE_PHASES:
        from architecture_review import validate_approved_architecture_evidence

        errors.extend(validate_approved_architecture_evidence(root))

    if target == "IMPLEMENTATION" and _component_design_required(root):
        from lld_validate import discover_lld_files

        if not discover_lld_files(root):
            errors.append(
                "IMPLEMENTATION requires LLD files because the risk profile "
                "marks component design as required"
            )

    if target == "PRODUCTION_READINESS":
        errors.extend(_verification_evidence_errors(root, state))

    if target == "COMPLETE":
        exempt = state.get("completionExemption")
        ready = state.get("readinessCriteriaMet") is True
        valid_exempt = (
            isinstance(exempt, dict)
            and str(exempt.get("reason") or "").strip()
            and validate_human_attestation_name(exempt.get("authorizedBy")) is None
        )
        if not ready and not valid_exempt:
            errors.append(
                "COMPLETE requires readinessCriteriaMet=true or completionExemption "
                "with authorizedBy and reason"
            )
        elif ready and not valid_exempt:
            errors.extend(_verification_evidence_errors(root, state))
    return errors


def validate_lifecycle_evidence(root: Path) -> list[str]:
    """Reject state that claims a later phase without the evidence that phase requires."""
    state_path = _eng(root) / "project-state.json"
    if not state_path.exists():
        return ["project-state.json missing"]
    state = load_json(state_path)
    phase = (state.get("lifecycle") or {}).get("phase")
    if phase not in PHASE_ORDER:
        return []
    errors: list[str] = []
    index = PHASE_ORDER.index(phase)
    # COMPLETE's transition preconditions include the architecture-evidence check.
    # Other approved phases are checked here so a hand-edited project-state.json
    # cannot claim implementation or production readiness without current evidence.
    if phase == "COMPLETE":
        errors.extend(transition_preconditions(root, "COMPLETE"))
    elif phase in APPROVED_EVIDENCE_PHASES:
        from architecture_review import validate_approved_architecture_evidence

        errors.extend(validate_approved_architecture_evidence(root))
        if index >= PHASE_ORDER.index("PRODUCTION_READINESS"):
            errors.extend(_verification_evidence_errors(root, state))
    if _component_design_required(root) and index >= PHASE_ORDER.index(
        "IMPLEMENTATION"
    ):
        from lld_validate import discover_lld_files

        if not discover_lld_files(root):
            errors.append(
                f"{phase} requires LLD files because component design is required"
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
    errors.extend(validate_lifecycle_evidence(root))
    from architecture_review import validate_architecture_review_document
    from lld_validate import validate_lld

    errors.extend(validate_architecture_review_document(root))
    errors.extend(validate_lld(root, require_files=False))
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


def _skip_block_reason(root: Path, phase: str) -> str | None:
    """Why a conditional phase cannot be skipped, or None if it is optional here."""
    if PHASE_CLASS.get(phase) == "mandatory":
        return "mandatory lifecycle phase"
    if phase == "HUMAN_DECISION_REQUIRED" and _human_decision_stop_required(root):
        return "outstanding human decisions"
    if phase == "COMPONENT_DESIGN" and _component_design_required(root):
        return "risk profile requires component design"
    if PHASE_CLASS.get(phase) == "conditional":
        return None
    return "unclassified lifecycle phase"


def plan_phase_transition(
    root: Path,
    current: str,
    target: str,
    *,
    force: bool,
    skip_reason: str = "",
) -> tuple[str | None, list[dict[str, str]]]:
    """Return (error, skipped optional phases). Skips are not applied here."""
    if current not in PHASE_ORDER or target not in PHASE_ORDER:
        return "unknown phase", []
    if current == target:
        return "already in target phase", []

    if (current, target) in REWORK_TRANSITIONS:
        pre = transition_preconditions(root, target)
        if pre:
            return "mandatory preconditions failed: " + "; ".join(pre), []
        return None, []

    ci, ti = PHASE_ORDER.index(current), PHASE_ORDER.index(target)
    if ti < ci:
        return "backward transitions are not allowed", []

    skipped_names = PHASE_ORDER[ci + 1 : ti]
    blocked: list[str] = []
    optional: list[str] = []
    for phase in skipped_names:
        reason = _skip_block_reason(root, phase)
        if reason:
            blocked.append(f"cannot skip {phase} ({reason})")
        else:
            optional.append(phase)

    if blocked:
        return (
            "mandatory preconditions failed: " + "; ".join(blocked),
            [],
        )

    if optional and not force:
        names = ", ".join(optional)
        return (
            f"invalid transition {current} -> {target} "
            f"(use --force to skip optional phases only: {names})",
            [],
        )
    if optional and not str(skip_reason or "").strip():
        names = ", ".join(optional)
        return (
            f"skipping optional phase(s) {names} requires an explicit --skip-reason",
            [],
        )

    pre = transition_preconditions(root, target)
    if pre:
        return "mandatory preconditions failed: " + "; ".join(pre), []

    recorded = [
        {"phase": phase, "reason": str(skip_reason).strip()} for phase in optional
    ]
    return None, recorded


def validate_phase_transition(
    root: Path,
    current: str,
    target: str,
    *,
    force: bool,
    skip_reason: str = "",
) -> str | None:
    err, _skipped = plan_phase_transition(
        root, current, target, force=force, skip_reason=skip_reason
    )
    return err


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


def _transitive_dependents(reverse: dict[str, list[str]], origin: str) -> set[str]:
    seen: set[str] = set()
    stack = list(reverse.get(origin, []))
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(reverse.get(node, []))
    return seen


def analyze_impact(
    root: Path,
    artifact_id: str,
    *,
    upstream_id: str | None,
) -> tuple[list[dict[str, str]], list[str]]:
    """Downstream impact of ``upstream_id`` or, when omitted, ``artifact_id``.

    ``--artifact`` is the focus and must be the changed artifact or one of its
    downstream dependents. Invalid graphs return errors and an empty report so
    callers cannot treat them as a successful analysis.
    """
    arts, reverse, graph_errors = _artifact_registry(root)
    errors = list(graph_errors)
    if artifact_id not in arts:
        errors.append(f"unknown artifact {artifact_id!r}")
    if upstream_id is not None and upstream_id not in arts:
        errors.append(f"unknown upstream artifact {upstream_id!r}")
    if errors:
        return [], errors

    changed = upstream_id or artifact_id
    descendants = _transitive_dependents(reverse, changed)
    if artifact_id != changed and artifact_id not in descendants:
        return [], [
            f"artifact {artifact_id!r} is not downstream of changed artifact {changed!r}"
        ]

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
