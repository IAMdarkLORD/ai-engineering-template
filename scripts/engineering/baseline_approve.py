"""Human attestation for architecture baseline approval (stdlib only).

``--approver`` is an attested display name. This offline CLI does not authenticate
that person. Approval requires the exact attestation phrase for the baseline
version. There is no ``--yes`` flag and no environment-variable bypass.

Writes are journaled so an interrupted approval can be resumed without
duplicating the audit row or reporting success while state and baseline disagree.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from architecture_review import (
    APPROVAL_PHASES,
    PACKAGE_REL,
    approval_package_errors,
    architecture_snapshot,
    assess_architecture_review,
)
from engineering_lib import (
    approval_attestation_phrase,
    load_json,
    render_approvals_document,
    validate_baseline,
    validate_findings,
    validate_human_attestation_name,
)
from io_utils import atomic_write_json, atomic_write_text
from lld_validate import validate_lld

ATTESTATION_NOTE = (
    "Human attestation only. This offline CLI does not authenticate the approver. "
    "The approver value is an attested name, not a verified identity. "
    "Silence, a recommendation, or a generated record is not consent."
)

JOURNAL_NAME = "approval-journal.json"
_JOURNAL_KEYS = (
    "schemaVersion",
    "approvalId",
    "approver",
    "architectureSnapshotSha256",
    "baselineBefore",
    "baselineAfter",
    "stateBefore",
    "stateAfter",
    "approvalsBefore",
    "approvalsAfter",
)


def _eng(root: Path) -> Path:
    return root / "docs" / "engineering"


def _baseline_path(root: Path) -> Path:
    return root / "docs" / "architecture" / "baseline" / "baseline.json"


def _state_path(root: Path) -> Path:
    return _eng(root) / "project-state.json"


def _approvals_path(root: Path) -> Path:
    return _eng(root) / "approvals.md"


def _journal_path(root: Path) -> Path:
    return _eng(root) / JOURNAL_NAME


def validate_approver(approver: str | None) -> str | None:
    return validate_human_attestation_name(approver)


def check_approval_prerequisites(
    root: Path, *, allow_already_approved_phase: bool = False
) -> list[str]:
    """Human-readable blockers. Empty when the package may be attested."""
    errors: list[str] = []
    errors.extend(validate_baseline(root))
    errors.extend(validate_findings(root))

    state = load_json(_state_path(root))
    phase = (state.get("lifecycle") or {}).get("phase")
    allowed = set(APPROVAL_PHASES)
    if allow_already_approved_phase:
        allowed.add("ARCHITECTURE_APPROVED")
    if phase not in allowed:
        errors.append(f"approval is not allowed from phase {phase}")

    assessment = assess_architecture_review(root)
    if not assessment["eligible"]:
        errors.extend(assessment["errors"])

    baseline = load_json(_baseline_path(root))
    version = str(baseline.get("version") or "")
    errors.extend(approval_package_errors(root, version))

    registry = load_json(_eng(root) / "artifact-dependencies.json")
    if not any(
        artifact.get("artifactId") == "HLD"
        or str(artifact.get("path") or "").endswith("hld.md")
        for artifact in registry.get("artifacts") or []
    ):
        errors.append("artifact registry has no HLD entry")

    errors.extend(validate_lld(root, require_files=False))
    return errors


def _eq(left: object, right: object) -> bool:
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def _read_json(path: Path) -> tuple[object | None, str | None]:
    if not path.exists():
        return None, None
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except json.JSONDecodeError as exc:
        return None, f"unrecoverable: {path.name} is malformed ({exc})"


def _sync_json(path: Path, before: object, after: object) -> str | None:
    current, err = _read_json(path)
    if err:
        return err
    if _eq(current, after):
        return None
    if _eq(current, before):
        if not isinstance(after, dict):
            return f"unrecoverable: intended {path.name} is not an object"
        atomic_write_json(path, after)
        return None
    return (
        f"unrecoverable: {path.name} matches neither the pre-approval snapshot "
        "nor the intended approval record"
    )


def _read_text(path: Path) -> str | None:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def _sync_text(path: Path, before: str | None, after: str) -> str | None:
    current = _read_text(path)
    if current == after:
        return None
    if current == before:
        atomic_write_text(path, after)
        return None
    return (
        f"unrecoverable: {path.name} matches neither the pre-approval snapshot "
        "nor the intended approval record"
    )


def _approval_consistent(root: Path) -> bool:
    baseline_path = _baseline_path(root)
    state_path = _state_path(root)
    if not baseline_path.exists() or not state_path.exists():
        return False
    baseline, berr = _read_json(baseline_path)
    state, serr = _read_json(state_path)
    if berr or serr or not isinstance(baseline, dict) or not isinstance(state, dict):
        return False
    version = str(baseline.get("version") or "")
    approval_id = baseline.get("approvalId")
    if baseline.get("status") != "approved":
        return False
    if (
        not approval_id
        or not baseline.get("approvedBy")
        or not baseline.get("approvedAt")
    ):
        return False
    if state.get("architectureBaselineVersion") != version:
        return False
    approvals = _read_text(_approvals_path(root)) or ""
    if str(approval_id) not in approvals:
        return False
    attestation = baseline.get("approvalAttestation")
    if not isinstance(attestation, dict):
        return False
    recorded = attestation.get("architectureSnapshotSha256")
    digest, _manifest, snap_errors = architecture_snapshot(root)
    if snap_errors or not digest or recorded != digest:
        return False
    return f"snapshot={digest}" in approvals


def _load_journal(path: Path) -> tuple[dict | None, str | None]:
    if not path.exists():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, (
            "unrecoverable: approval journal is malformed and cannot be "
            f"recovered safely ({exc})"
        )
    if not isinstance(data, dict) or any(key not in data for key in _JOURNAL_KEYS):
        return None, (
            "unrecoverable: approval journal is incomplete and cannot be "
            "recovered safely"
        )
    if data.get("schemaVersion") != 1:
        return None, "unrecoverable: approval journal schemaVersion is unsupported"
    return data, None


def _apply_journal(
    root: Path, journal: dict, *, interrupt_after: str | None
) -> str | None:
    err = _sync_json(
        _baseline_path(root), journal["baselineBefore"], journal["baselineAfter"]
    )
    if err:
        return err
    if interrupt_after == "baseline":
        return "INTERRUPTED:baseline"
    err = _sync_json(_state_path(root), journal["stateBefore"], journal["stateAfter"])
    if err:
        return err
    if interrupt_after == "state":
        return "INTERRUPTED:state"
    err = _sync_text(
        _approvals_path(root), journal["approvalsBefore"], journal["approvalsAfter"]
    )
    if err:
        return err
    if interrupt_after == "approvals":
        return "INTERRUPTED:approvals"
    if not _approval_consistent(root):
        return (
            "unrecoverable: project state and baseline disagree after approval writes"
        )
    _journal_path(root).unlink(missing_ok=True)
    return None


def _state_after_approval(
    state: dict, *, version: str, approver: str, approval_id: str, now: str
) -> dict:
    updated = json.loads(json.dumps(state))
    updated["architectureBaselineVersion"] = version
    lifecycle = updated.setdefault("lifecycle", {})
    if lifecycle.get("phase") in APPROVAL_PHASES:
        lifecycle["phase"] = "ARCHITECTURE_APPROVED"
        lifecycle["status"] = "in_progress"
    updated["lastCompletedOperation"] = {
        "at": now,
        "operation": "approve_baseline",
        "notes": (
            f"version={version} attestedApprover={approver} approvalId={approval_id} "
            "identityAuthentication=not_performed"
        ),
    }
    return updated


def _baseline_after_approval(
    baseline: dict, *, approver: str, approval_id: str, now: str, snapshot: str
) -> dict:
    updated = json.loads(json.dumps(baseline))
    updated["status"] = "approved"
    updated["approvedAt"] = now
    updated["approvedBy"] = approver
    updated["approvalId"] = approval_id
    updated["approvalAttestation"] = {
        "approverAttestedName": approver,
        "identityAuthentication": "not_performed",
        "confirmation": "explicit_attestation_phrase",
        "architectureSnapshotSha256": snapshot,
        "note": ATTESTATION_NOTE,
    }
    return updated


def _approval_row(
    now: str, approval_id: str, version: str, approver: str, snapshot: str
) -> str:
    return (
        f"| {now} | {approval_id} | architecture baseline {version} | "
        f"{approver} | attested via approve-baseline; identity not authenticated; "
        f"snapshot={snapshot} |\n"
    )


def _current_snapshot(root: Path) -> tuple[str | None, str | None]:
    digest, _manifest, errors = architecture_snapshot(root)
    if errors or not digest:
        return None, "approval prerequisites not met:\n  - " + "\n  - ".join(
            errors or ["architecture snapshot could not be computed"]
        )
    return digest, None


def _commit(
    root: Path, journal: dict, *, interrupt_after: str | None
) -> tuple[bool, str, bool]:
    atomic_write_json(_journal_path(root), journal)
    if interrupt_after == "journal":
        return False, "interrupted after journal", False
    err = _apply_journal(root, journal, interrupt_after=interrupt_after)
    if err is None:
        version = journal["baselineAfter"]["version"]
        approver = journal["approver"]
        return True, f"baseline {version} approved by {approver}", False
    if err.startswith("INTERRUPTED:"):
        return False, f"interrupted after {err.split(':', 1)[1]}", False
    return False, err, False


def _resume(
    root: Path,
    journal: dict,
    *,
    approver: str,
    attest: str | None,
    interrupt_after: str | None,
) -> tuple[bool, str, bool]:
    if journal.get("approver") != approver:
        return (
            False,
            "recovery journal belongs to a different attested approver",
            False,
        )
    version = str(journal["baselineAfter"].get("version") or "")
    digest, snap_err = _current_snapshot(root)
    recorded = journal.get("architectureSnapshotSha256")
    if snap_err or digest != recorded:
        return (
            False,
            "unrecoverable: approval journal architecture snapshot does not match "
            "the current architecture; refusing to approve changed content",
            False,
        )
    expected = approval_attestation_phrase(version)
    if attest is not None and attest != expected:
        return (
            False,
            "attestation phrase does not match; human confirmation must be exactly: "
            + expected,
            False,
        )
    if interrupt_after:
        return (
            False,
            "interrupted recovery must be retried without a new interrupt",
            False,
        )
    err = _apply_journal(root, journal, interrupt_after=None)
    if err is None:
        return True, f"baseline {version} approved by {approver} (recovered)", False
    return False, err, False


def _reject_baseline(
    root: Path, *, approver: str, attest: str | None
) -> tuple[bool, str, bool]:
    baseline = load_json(_baseline_path(root))
    version = str(baseline.get("version") or "")
    expected = approval_attestation_phrase(version, decision="reject")
    if attest != expected:
        return (
            False,
            "rejection requires the exact attestation phrase: " + expected,
            False,
        )
    if _approval_consistent(root):
        return False, f"baseline {version} is already approved", False
    phase = (load_json(_state_path(root)).get("lifecycle") or {}).get("phase")
    if phase not in APPROVAL_PHASES and phase != "ARCHITECTURE_DRAFT":
        return False, f"rejection is not available from phase {phase}", False
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rejection_id = f"BASELINE-REJECTION-{version}"
    row = (
        f"| {now} | {rejection_id} | architecture baseline {version} | "
        f"{approver} | rejected by explicit attestation; baseline not approved |\n"
    )
    approvals = _approvals_path(root)
    before = _read_text(approvals)
    if before and rejection_id in before:
        text = before
    else:
        text = render_approvals_document(before, row)
    atomic_write_text(approvals, text)
    state = load_json(_state_path(root))
    state["lastCompletedOperation"] = {
        "at": now,
        "operation": "reject_baseline",
        "notes": (
            f"version={version} attestedApprover={approver} "
            "identityAuthentication=not_performed"
        ),
    }
    atomic_write_json(_state_path(root), state)
    return (
        False,
        f"baseline {version} rejected by {approver}; baseline remains unapproved",
        False,
    )


def approve_baseline(
    root: Path,
    *,
    approver: str,
    attest: str | None = None,
    decision: str = "approve",
    _interrupt_after: str | None = None,
) -> tuple[bool, str, bool]:
    """Return (success, message, idempotent_duplicate).

    ``_interrupt_after`` is a test hook (``journal``, ``baseline``, ``state``,
    ``approvals``). It is not exposed by the CLI.
    """
    name_err = validate_approver(approver)
    if name_err:
        return False, name_err, False
    approver = approver.strip()
    if decision not in ("approve", "reject"):
        return False, f"decision {decision!r} must be approve or reject", False

    journal, journal_err = _load_journal(_journal_path(root))
    if journal_err:
        return False, journal_err, False
    if journal is not None:
        if decision == "reject":
            return (
                False,
                "an in-progress approval journal must be recovered or removed before rejection",
                False,
            )
        return _resume(
            root,
            journal,
            approver=approver,
            attest=attest,
            interrupt_after=_interrupt_after,
        )

    if decision == "reject":
        return _reject_baseline(root, approver=approver, attest=attest)

    if _approval_consistent(root):
        baseline = load_json(_baseline_path(root))
        return (
            True,
            "baseline {version} already approved by {who} at {when}".format(
                version=baseline.get("version"),
                who=baseline.get("approvedBy"),
                when=baseline.get("approvedAt"),
            ),
            True,
        )

    baseline = load_json(_baseline_path(root))
    state = load_json(_state_path(root))
    version = str(baseline.get("version") or "")
    if baseline.get("status") == "approved":
        state_version = state.get("architectureBaselineVersion")
        if state_version not in (None, "", version):
            return (
                False,
                "baseline already approved at a different version; bump baseline.json version "
                "and complete review before a new approval",
                False,
            )
        if str(baseline.get("approvedBy") or "").strip() != approver:
            return (
                False,
                "partial approval is attested by "
                f"{baseline.get('approvedBy')!r}; retry must use the same approver",
                False,
            )
        blockers = check_approval_prerequisites(root, allow_already_approved_phase=True)
        if blockers:
            return (
                False,
                "approval prerequisites not met:\n  - " + "\n  - ".join(blockers),
                False,
            )
        snapshot, snap_err = _current_snapshot(root)
        if snap_err or not snapshot:
            return (
                False,
                snap_err or "architecture snapshot could not be computed",
                False,
            )
        now = str(
            baseline.get("approvedAt")
            or datetime.now(timezone.utc).isoformat(timespec="seconds")
        )
        approval_id = str(baseline.get("approvalId") or f"BASELINE-APPROVAL-{version}")
        recorded = (baseline.get("approvalAttestation") or {}).get(
            "architectureSnapshotSha256"
        )
        if recorded != snapshot:
            return (
                False,
                "baseline approval is bound to a different architecture snapshot. "
                "Set status back to draft, bump the baseline version, re-review, "
                "regenerate the approval package, and attest the new version. "
                "This command will not rebind an existing approval or refresh fingerprints.",
                False,
            )
        approvals_before = _read_text(_approvals_path(root))
        row = _approval_row(now, approval_id, version, approver, snapshot)
        journal = {
            "schemaVersion": 1,
            "approvalId": approval_id,
            "approver": approver,
            "architectureSnapshotSha256": snapshot,
            "baselineBefore": baseline,
            "baselineAfter": baseline,
            "stateBefore": state,
            "stateAfter": _state_after_approval(
                state,
                version=version,
                approver=approver,
                approval_id=approval_id,
                now=now,
            ),
            "approvalsBefore": approvals_before,
            "approvalsAfter": render_approvals_document(approvals_before, row),
        }
        return _commit(root, journal, interrupt_after=None)

    if not version or version == "0.0.0":
        return (
            False,
            "baseline version must be set above 0.0.0 before approval (document versioning policy)",
            False,
        )

    blockers = check_approval_prerequisites(root)
    if blockers:
        return (
            False,
            "approval prerequisites not met:\n  - " + "\n  - ".join(blockers),
            False,
        )

    expected = approval_attestation_phrase(version)
    if attest != expected:
        return (
            False,
            "explicit human attestation required. This CLI does not authenticate identity "
            f"and will not infer consent. Pass --attest exactly: {expected}",
            False,
        )

    snapshot, snap_err = _current_snapshot(root)
    if snap_err or not snapshot:
        return False, snap_err or "architecture snapshot could not be computed", False
    package_path = root / PACKAGE_REL
    package = load_json(package_path)
    if package.get("architectureSnapshotSha256") != snapshot:
        return (
            False,
            "approval package snapshot does not match the current architecture. "
            "Regenerate the package. The CLI will not refresh reviewer fingerprints.",
            False,
        )

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    approval_id = f"BASELINE-APPROVAL-{version}"
    approvals_before = _read_text(_approvals_path(root))
    row = _approval_row(now, approval_id, version, approver, snapshot)
    journal = {
        "schemaVersion": 1,
        "approvalId": approval_id,
        "approver": approver,
        "architectureSnapshotSha256": snapshot,
        "baselineBefore": baseline,
        "baselineAfter": _baseline_after_approval(
            baseline,
            approver=approver,
            approval_id=approval_id,
            now=now,
            snapshot=snapshot,
        ),
        "stateBefore": state,
        "stateAfter": _state_after_approval(
            state, version=version, approver=approver, approval_id=approval_id, now=now
        ),
        "approvalsBefore": approvals_before,
        "approvalsAfter": render_approvals_document(approvals_before, row),
    }
    return _commit(root, journal, interrupt_after=_interrupt_after)
