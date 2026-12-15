"""Human-only architecture baseline approval (stdlib only)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from engineering_lib import load_json, validate_baseline, validate_findings
from lld_validate import validate_lld
from io_utils import atomic_write_json, atomic_write_text

FORBIDDEN_APPROVERS = frozenset(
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
    }
)

APPROVAL_ID_RE = re.compile(r"^BASELINE-APPROVAL-\d+\.\d+\.\d+$")


def _eng(root: Path) -> Path:
    return root / "docs" / "engineering"


def check_approval_prerequisites(root: Path) -> list[str]:
    """Returns human-readable blockers (empty if ready)."""
    errors: list[str] = []
    errors.extend(validate_baseline(root))
    errors.extend(validate_findings(root))

    findings = load_json(_eng(root) / "findings.json")
    for f in findings.get("findings", []):
        sev = f.get("severity")
        st = f.get("remediationStatus", "open")
        if sev in ("critical", "high") and st in ("open", None):
            errors.append(
                f"finding {f.get('findingId')}: open {sev} severity blocks approval"
            )

    state = load_json(_eng(root) / "project-state.json")
    for oid in state.get("outstandingHumanDecisions", []):
        errors.append(f"outstanding human decision {oid} blocks approval")

    decisions = load_json(_eng(root) / "decisions.json")
    for d in decisions.get("decisions", []):
        if d.get("authority") == "HUMAN_APPROVAL_REQUIRED" and d.get("status") in (
            "proposed",
            None,
        ):
            errors.append(
                f"decision {d.get('decisionId')}: HUMAN_APPROVAL_REQUIRED and not accepted"
            )

    for asm in load_json(_eng(root) / "assumptions.json").get("assumptions", []):
        if asm.get("humanApprovalRequired") and asm.get("status") == "open":
            errors.append(
                f"assumption {asm.get('assumptionId')}: requires human approval (open)"
            )

    errors.extend(validate_lld(root, require_files=False))
    return errors


def validate_approver(approver: str | None) -> str | None:
    if approver is None or not str(approver).strip():
        return "approver identity is required (human name or account); cannot infer from AI"
    name = str(approver).strip()
    if name.lower() in FORBIDDEN_APPROVERS:
        return f"approver {name!r} is not authorized for baseline approval"
    if len(name) < 2:
        return "approver identity too short"
    return None


def approve_baseline(
    root: Path,
    *,
    approver: str,
    approval_id: str | None = None,
) -> tuple[bool, str, bool]:
    """
    Returns (success, message, idempotent_duplicate).
    Never treats AI output as approval — caller must pass explicit human approver.
    """
    err = validate_approver(approver)
    if err:
        return False, err, False

    baseline_path = root / "docs" / "architecture" / "baseline" / "baseline.json"
    state_path = _eng(root) / "project-state.json"
    approvals_path = _eng(root) / "approvals.md"

    baseline = load_json(baseline_path)
    state = load_json(state_path)
    version = str(baseline.get("version", ""))
    if not version or version == "0.0.0":
        return (
            False,
            "baseline version must be set above 0.0.0 before approval (document versioning policy)",
            False,
        )

    existing_by = baseline.get("approvedBy")
    existing_at = baseline.get("approvedAt")
    if (
        baseline.get("status") == "approved"
        and state.get("architectureBaselineVersion") == version
        and existing_by
    ):
        return (
            True,
            f"baseline {version} already approved by {existing_by} at {existing_at}",
            True,
        )

    if (
        baseline.get("status") == "approved"
        and state.get("architectureBaselineVersion") != version
    ):
        return (
            False,
            "baseline already approved at a different version; bump baseline.json version "
            "and complete review before a new approval",
            False,
        )

    blockers = check_approval_prerequisites(root)
    if blockers:
        return (
            False,
            "approval prerequisites not met:\n  - " + "\n  - ".join(blockers),
            False,
        )

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    aid = approval_id or f"BASELINE-APPROVAL-{version}"

    baseline["status"] = "approved"
    baseline["approvedAt"] = now
    baseline["approvedBy"] = approver.strip()
    baseline["approvalId"] = aid
    atomic_write_json(baseline_path, baseline)

    state["architectureBaselineVersion"] = version
    if state.get("lifecycle", {}).get("phase") in (
        "INTERNAL_REVIEW",
        "HUMAN_DECISION_REQUIRED",
        "ARCHITECTURE_DRAFT",
    ):
        state.setdefault("lifecycle", {})["phase"] = "ARCHITECTURE_APPROVED"
    state["lifecycle"]["status"] = "in_progress"
    state["lastCompletedOperation"] = {
        "at": now,
        "operation": "approve_baseline",
        "notes": f"version={version} approver={approver.strip()} approvalId={aid}",
    }
    atomic_write_json(state_path, state)

    row = (
        f"| {now} | {aid} | architecture baseline {version} | "
        f"{approver.strip()} | frozen via approve-baseline CLI |\n"
    )
    if approvals_path.exists():
        text = approvals_path.read_text(encoding="utf-8")
        if not text.endswith("\n"):
            text += "\n"
        text += row
    else:
        text = (
            "# Engineering approvals\n\n"
            "| Date (UTC) | ID | Scope | Approver | Notes |\n"
            "|---|---|---|---|---|\n" + row
        )
    atomic_write_text(approvals_path, text)

    return True, f"baseline {version} approved by {approver.strip()}", False
