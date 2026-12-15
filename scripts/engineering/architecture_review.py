"""Architecture review completion evidence (stdlib only).

An empty findings file or a prose summary is not proof that a review happened.
Eligibility is recomputed from reviewer report files, findings, and artifacts.
"""

from __future__ import annotations

import json
from pathlib import Path

from engineering_lib import load_json, validate_human_attestation_name

REVIEW_STATUSES = (
    "not_started",
    "in_progress",
    "completed_with_blockers",
    "completed_eligible",
)
REVIEWER_STATUSES = ("not_started", "in_progress", "completed", "exempt")
ARCH_REVIEWER = "architecture-reviewer"
DB_REVIEWER = "database-reviewer"
SEC_REVIEWER = "security-reviewer"
PERF_REVIEWER = "performance-reviewer"

HLD_REL = "docs/architecture/hld.md"
BASELINE_REL = "docs/architecture/baseline/baseline.json"
REVIEW_REL = "docs/engineering/architecture-review.json"
PACKAGE_REL = "docs/engineering/architecture-approval-package.json"

EARLY_PHASES = ("DISCOVERY", "REQUIREMENTS_DRAFT", "ARCHITECTURE_DRAFT")
APPROVAL_PHASES = ("INTERNAL_REVIEW", "HUMAN_DECISION_REQUIRED")

_SENSITIVE_TOKENS = (
    "authentication",
    "authorization",
    "pii",
    "secret",
    "credential",
    "payment",
)
_PERF_TOKENS = ("qps", "latency", "throughput", "p95", "p99")


def _eng(root: Path) -> Path:
    return root / "docs" / "engineering"


def applicable_reviewers(baseline: dict) -> list[tuple[str, str]]:
    """Reviewers required for this baseline. Architecture review is always required."""
    required = [
        (
            ARCH_REVIEWER,
            "architecture approval always requires architecture-reviewer",
        )
    ]
    scope = (
        baseline.get("reviewScope")
        if isinstance(baseline.get("reviewScope"), dict)
        else {}
    )
    # Design content only. Approval metadata must not invent new reviewer requirements.
    blob = json.dumps(
        {
            "components": baseline.get("components"),
            "dataOwnership": baseline.get("dataOwnership"),
            "interfaces": baseline.get("interfaces"),
            "constraints": baseline.get("constraints"),
            "reviewScope": scope,
        },
        sort_keys=True,
    ).lower()
    if baseline.get("dataOwnership") or scope.get("persistence"):
        required.append(
            (DB_REVIEWER, "baseline declares data ownership or persistence")
        )
    if scope.get("authenticationOrSensitiveData") or any(
        token in blob for token in _SENSITIVE_TOKENS
    ):
        required.append((SEC_REVIEWER, "authentication or sensitive data is in scope"))
    if scope.get("performanceSensitive") or any(
        token in blob for token in _PERF_TOKENS
    ):
        required.append(
            (PERF_REVIEWER, "performance-sensitive NFRs or hot paths are in scope")
        )
    return required


def hld_completeness_errors(root: Path, baseline: dict) -> list[str]:
    errors: list[str] = []
    path = root / HLD_REL
    if not path.is_file():
        return [f"HLD missing at {HLD_REL}"]
    text = path.read_text(encoding="utf-8")
    if len(text.strip()) < 200:
        errors.append("HLD is too short to describe the architecture")
    components = baseline.get("components") or []
    if not components:
        errors.append("baseline has no components")
    for comp in components:
        cid = comp.get("componentId")
        if not cid:
            errors.append("baseline component missing componentId")
            continue
        if not str(comp.get("responsibility") or "").strip():
            errors.append(f"baseline component {cid} missing responsibility")
        if cid not in text:
            errors.append(f"HLD does not reference component {cid}")
    return errors


def _reviewer_report_errors(root: Path, reviewer: str, report_rel: str) -> list[str]:
    path = root / report_rel
    if not path.is_file():
        return [
            f"reviewer {reviewer}: report missing at {report_rel} "
            "(a generated summary is not completion evidence)"
        ]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [
            f"reviewer {reviewer}: report is not JSON ({exc}); "
            "a prose summary is not completion evidence"
        ]
    if not isinstance(data, dict):
        return [f"reviewer {reviewer}: report must be a JSON object"]
    errors: list[str] = []
    if data.get("schemaVersion") != 1:
        errors.append(f"reviewer {reviewer}: report schemaVersion must be 1")
    if data.get("reviewer") != reviewer:
        errors.append(
            f"reviewer {reviewer}: report reviewer is {data.get('reviewer')!r}"
        )
    if data.get("status") != "completed":
        errors.append(f"reviewer {reviewer}: report status must be completed")
    if not str(data.get("completedAt") or "").strip():
        errors.append(f"reviewer {reviewer}: report completedAt is required")
    if data.get("method") != "independent-reviewer-agent":
        errors.append(
            f"reviewer {reviewer}: method must be independent-reviewer-agent "
            "(a generated summary is not completion evidence)"
        )
    if data.get("checklistCompleted") is not True:
        errors.append(
            f"reviewer {reviewer}: checklistCompleted must be true "
            "(a summary does not complete the review)"
        )
    arts = data.get("artifactsReviewed")
    if not isinstance(arts, list) or not arts:
        errors.append(
            f"reviewer {reviewer}: artifactsReviewed must be a non-empty array"
        )
    elif any(not isinstance(a, str) or not a.strip() for a in arts):
        errors.append(f"reviewer {reviewer}: artifactsReviewed entries must be paths")
    else:
        for rel in arts:
            if not (root / rel).is_file():
                errors.append(
                    f"reviewer {reviewer}: reviewed artifact missing at {rel}"
                )
    if not isinstance(data.get("findingIds"), list):
        errors.append(
            f"reviewer {reviewer}: findingIds must be an array (empty if there were none)"
        )
    return errors


def _exemption_errors(entry: dict) -> list[str]:
    reviewer = entry.get("reviewer")
    if reviewer == ARCH_REVIEWER:
        return [f"reviewer {ARCH_REVIEWER} cannot be exempted"]
    reason = str(entry.get("exemptionReason") or "").strip()
    if len(reason) < 10:
        return [
            f"reviewer {reviewer}: exemptionReason must explain why this review does not apply"
        ]
    name_err = validate_human_attestation_name(entry.get("exemptedBy"))
    if name_err:
        return [
            f"reviewer {reviewer}: exemption requires a human exemptedBy ({name_err})"
        ]
    return []


def summarize_findings(findings: list[dict]) -> dict[str, int]:
    open_critical = 0
    open_high = 0
    accepted_high = 0
    for finding in findings:
        sev = finding.get("severity")
        status = finding.get("remediationStatus") or "open"
        if sev == "critical" and status != "remediated":
            open_critical += 1
        elif sev == "high":
            if status == "accepted" and _high_acceptance_ok(finding):
                accepted_high += 1
            elif status != "remediated":
                open_high += 1
    return {
        "total": len(findings),
        "openCritical": open_critical,
        "openHigh": open_high,
        "acceptedHigh": accepted_high,
    }


def _high_acceptance_ok(finding: dict) -> bool:
    acceptance = finding.get("acceptance")
    if not isinstance(acceptance, dict):
        return False
    if validate_human_attestation_name(acceptance.get("acceptedBy")):
        return False
    if not str(acceptance.get("acceptedAt") or "").strip():
        return False
    if len(str(acceptance.get("reason") or "").strip()) < 10:
        return False
    return True


def finding_blocker_errors(root: Path, findings: list[dict]) -> list[str]:
    errors: list[str] = []
    approvals = _eng(root) / "approvals.md"
    approval_text = approvals.read_text(encoding="utf-8") if approvals.is_file() else ""
    for finding in findings:
        fid = finding.get("findingId") or "?"
        sev = finding.get("severity")
        status = finding.get("remediationStatus") or "open"
        if sev == "critical" and status != "remediated":
            errors.append(
                f"finding {fid}: unresolved critical severity blocks approval "
                "(critical findings must be remediated)"
            )
        elif sev == "high" and status not in ("remediated", "accepted"):
            errors.append(
                f"finding {fid}: unresolved high severity blocks approval "
                "unless explicitly accepted through the documented human process"
            )
        elif sev == "high" and status == "accepted":
            if not _high_acceptance_ok(finding):
                errors.append(
                    f"finding {fid}: high acceptance requires acceptedBy, acceptedAt, "
                    "and a reason on the finding"
                )
            elif fid not in approval_text:
                errors.append(
                    f"finding {fid}: high acceptance must be recorded in approvals.md"
                )
    return errors


def _decision_blocker_errors(root: Path) -> list[str]:
    errors: list[str] = []
    state = load_json(_eng(root) / "project-state.json")
    for oid in state.get("outstandingHumanDecisions") or []:
        errors.append(f"outstanding human decision {oid} blocks approval")
    decisions = load_json(_eng(root) / "decisions.json")
    for decision in decisions.get("decisions") or []:
        if decision.get("authority") == "HUMAN_APPROVAL_REQUIRED" and decision.get(
            "status"
        ) in ("proposed", None, ""):
            errors.append(
                f"decision {decision.get('decisionId')}: HUMAN_APPROVAL_REQUIRED and not accepted"
            )
    for assumption in (
        load_json(_eng(root) / "assumptions.json").get("assumptions") or []
    ):
        if (
            assumption.get("humanApprovalRequired")
            and assumption.get("status") == "open"
        ):
            errors.append(
                f"assumption {assumption.get('assumptionId')}: requires human approval (open)"
            )
    return errors


def _summary_errors(recorded: dict, actual: dict[str, int]) -> list[str]:
    summary = recorded.get("findingsSummary")
    if not isinstance(summary, dict):
        return ["architecture review findingsSummary is required to complete a review"]
    errors = []
    for key, value in actual.items():
        if summary.get(key) != value:
            errors.append(
                f"architecture review findingsSummary.{key} is {summary.get(key)!r} "
                f"but findings.json indicates {value}"
            )
    return errors


def load_review_document(root: Path) -> tuple[dict | None, str | None]:
    path = root / REVIEW_REL
    if not path.is_file():
        return None, (
            "architecture review has not started "
            "(an empty findings file is not review evidence)"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, f"architecture-review.json is malformed ({exc})"
    if not isinstance(data, dict):
        return None, "architecture-review.json must be a JSON object"
    return data, None


def assess_architecture_review(root: Path) -> dict:
    """Recompute review status from evidence. Does not trust a status field alone."""
    data, load_err = load_review_document(root)
    if data is None:
        return {
            "status": "not_started",
            "recordedStatus": None,
            "errors": [load_err or "architecture review record missing"],
            "eligible": False,
        }

    errors: list[str] = []
    if data.get("schemaVersion") != 1:
        errors.append("architecture-review.json schemaVersion must be 1")
    recorded = data.get("status")
    if recorded not in REVIEW_STATUSES:
        errors.append(f"architecture review status {recorded!r} is invalid")
        recorded = "not_started"

    baseline_path = root / BASELINE_REL
    baseline: dict = {}
    if baseline_path.is_file():
        try:
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"baseline.json is malformed ({exc})")
    else:
        errors.append("baseline.json missing")

    reviewers = data.get("reviewers")
    if not isinstance(reviewers, list):
        errors.append("architecture review reviewers must be an array")
        reviewers = []

    by_name: dict[str, dict] = {}
    reviewer_errors: list[str] = []
    any_started = False
    for entry in reviewers:
        if not isinstance(entry, dict):
            reviewer_errors.append(
                "architecture review reviewer entry must be an object"
            )
            continue
        name = entry.get("reviewer")
        status = entry.get("status")
        if not name or not isinstance(name, str):
            reviewer_errors.append(
                "architecture review reviewer entry missing reviewer"
            )
            continue
        if status not in REVIEWER_STATUSES:
            reviewer_errors.append(f"reviewer {name}: invalid status {status!r}")
            continue
        by_name[name] = entry
        if status in ("in_progress", "completed", "exempt"):
            any_started = True
        if status == "completed":
            report_rel = entry.get("reportPath")
            if not isinstance(report_rel, str) or not report_rel.strip():
                reviewer_errors.append(
                    f"reviewer {name}: completed status requires reportPath "
                    "(a summary field is not completion evidence)"
                )
            else:
                reviewer_errors.extend(_reviewer_report_errors(root, name, report_rel))
        elif status == "exempt":
            reviewer_errors.extend(_exemption_errors(entry))

    for name, reason in applicable_reviewers(baseline):
        entry = by_name.get(name)
        if entry is None:
            reviewer_errors.append(
                f"reviewer {name} is required ({reason}) but has no completion record"
            )
        elif entry.get("status") not in ("completed", "exempt"):
            reviewer_errors.append(f"reviewer {name} has not completed ({reason})")

    findings_doc = load_json(_eng(root) / "findings.json")
    findings = findings_doc.get("findings") or []
    actual_summary = summarize_findings(findings)
    content_errors: list[str] = []
    content_errors.extend(finding_blocker_errors(root, findings))
    content_errors.extend(_decision_blocker_errors(root))
    content_errors.extend(hld_completeness_errors(root, baseline))

    reviewed = data.get("artifactsReviewed")
    if recorded in ("completed_eligible", "completed_with_blockers"):
        if not isinstance(reviewed, list):
            content_errors.append(
                "architecture review artifactsReviewed must be an array"
            )
        else:
            for rel in (HLD_REL, BASELINE_REL):
                if rel not in reviewed:
                    content_errors.append(f"architecture review did not record {rel}")
                elif not (root / rel).is_file():
                    content_errors.append(
                        f"architecture review lists missing artifact {rel}"
                    )
        if not str(data.get("completedAt") or "").strip():
            content_errors.append("architecture review completedAt is required")
        content_errors.extend(_summary_errors(data, actual_summary))

    if reviewer_errors:
        computed = "not_started" if not any_started else "in_progress"
    elif content_errors:
        computed = "completed_with_blockers"
    else:
        computed = "completed_eligible"
        if recorded in ("completed_eligible", "completed_with_blockers"):
            if not isinstance(reviewed, list) or HLD_REL not in reviewed:
                computed = "completed_with_blockers"

    if computed == "not_started":
        errors.append(
            "architecture review has not started "
            "(an empty findings file is not review evidence)"
        )
    elif computed == "in_progress":
        errors.append("architecture review is in progress")
    elif computed == "completed_with_blockers":
        errors.append("architecture review completed with blockers")

    errors.extend(reviewer_errors)
    errors.extend(content_errors)

    if recorded != computed:
        errors.append(
            f"review record status {recorded!r} is not supported by reviewer evidence "
            f"(evidence status {computed}; a generated summary is not completion)"
        )

    eligible = (
        computed == "completed_eligible"
        and recorded == "completed_eligible"
        and not errors
    )
    return {
        "status": computed,
        "recordedStatus": recorded,
        "errors": errors,
        "eligible": eligible,
    }


def approval_package_errors(root: Path, baseline_version: str) -> list[str]:
    path = root / PACKAGE_REL
    if not path.is_file():
        return [
            f"architecture approval package missing at {PACKAGE_REL} "
            "(the orchestrator must present the package before approval)"
        ]
    try:
        package = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"architecture approval package is malformed ({exc})"]
    if not isinstance(package, dict):
        return ["architecture approval package must be a JSON object"]
    errors: list[str] = []
    if package.get("schemaVersion") != 1:
        errors.append("architecture approval package schemaVersion must be 1")
    if package.get("baselineVersion") != baseline_version:
        errors.append(
            "architecture approval package baselineVersion "
            f"{package.get('baselineVersion')!r} != baseline {baseline_version!r}"
        )
    recommendation = str(package.get("recommendation") or "").strip()
    if len(recommendation) < 15:
        errors.append("architecture approval package recommendation is missing")
    if package.get("reviewStatus") != "completed_eligible":
        errors.append(
            "architecture approval package reviewStatus must be completed_eligible"
        )
    state = load_json(_eng(root) / "project-state.json")
    outstanding = list(state.get("outstandingHumanDecisions") or [])
    packaged = package.get("outstandingDecisions")
    if not isinstance(packaged, list) or sorted(packaged) != sorted(outstanding):
        errors.append(
            "architecture approval package outstandingDecisions does not match project-state"
        )
    if not isinstance(package.get("risks"), list):
        errors.append("architecture approval package risks must be an array")
    return errors


def validate_architecture_review_document(root: Path) -> list[str]:
    """Structural check used by validate --target all. Does not require a finished review."""
    state_path = _eng(root) / "project-state.json"
    phase = None
    if state_path.is_file():
        try:
            phase = (
                json.loads(state_path.read_text(encoding="utf-8"))
                .get("lifecycle", {})
                .get("phase")
            )
        except json.JSONDecodeError:
            phase = None
    path = root / REVIEW_REL
    if not path.is_file():
        if phase in EARLY_PHASES or phase is None:
            return []
        return [
            f"{REVIEW_REL} missing (required once the project leaves architecture draft)"
        ]
    data, err = load_review_document(root)
    if data is None:
        return [err or "architecture-review.json unreadable"]
    errors: list[str] = []
    if data.get("schemaVersion") != 1:
        errors.append("architecture-review.json schemaVersion must be 1")
    if data.get("status") not in REVIEW_STATUSES:
        errors.append(
            f"architecture-review.json status {data.get('status')!r} is invalid"
        )
    if not isinstance(data.get("reviewers"), list):
        errors.append("architecture-review.json reviewers must be an array")
    summary = data.get("findingsSummary")
    if summary is not None and not isinstance(summary, dict):
        errors.append("architecture-review.json findingsSummary must be an object")
    if data.get("status") == "completed_eligible":
        assessment = assess_architecture_review(root)
        if not assessment["eligible"]:
            errors.extend(assessment["errors"])
    return errors
