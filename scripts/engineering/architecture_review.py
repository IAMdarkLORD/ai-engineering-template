"""Architecture review completion evidence (stdlib only).

An empty findings file or a prose summary is not proof that a review happened.
Eligibility is recomputed from reviewer report files, findings, and artifacts.

v2.0.3 review evidence is content-addressed (evidenceFormat 2). A v2.0.2 report
that only lists paths is not evidence. The CLI does not invent hashes for it.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from engineering_lib import (
    APPROVED_EVIDENCE_PHASES,
    BASELINE_REL,
    SHA256_RE,
    canonical_json,
    exemption_attestation_phrase,
    fingerprint_path,
    load_json,
    render_approvals_document,
    safe_project_path,
    sha256_hex,
    validate_human_attestation_name,
)
from io_utils import atomic_write_json, atomic_write_text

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
KNOWN_REVIEWERS = (ARCH_REVIEWER, DB_REVIEWER, SEC_REVIEWER, PERF_REVIEWER)
EVIDENCE_FORMAT = 2

HLD_REL = "docs/architecture/hld.md"
REVIEW_REL = "docs/engineering/architecture-review.json"
PACKAGE_REL = "docs/engineering/architecture-approval-package.json"
EXEMPTIONS_REL = "docs/engineering/review-exemptions.json"
FINDINGS_REL = "docs/engineering/findings.json"
DECISIONS_REL = "docs/engineering/decisions.json"
ASSUMPTIONS_REL = "docs/engineering/assumptions.json"
JOURNAL_REL = "docs/engineering/approval-journal.json"

EARLY_PHASES = ("DISCOVERY", "REQUIREMENTS_DRAFT", "ARCHITECTURE_DRAFT")
APPROVAL_PHASES = ("INTERNAL_REVIEW", "HUMAN_DECISION_REQUIRED")

# Supplementary signals. Structured reviewScope flags force a reviewer on, but a
# false flag does not suppress a hit in the design or the architecture documents.
_SENSITIVE_TOKENS = (
    "authentication",
    "authorization",
    "pii",
    "secret",
    "credential",
    "payment",
    "password",
)
_PERF_TOKENS = ("qps", "latency", "throughput", "p95", "p99")
_DB_TOKENS = ("database", "postgresql", "postgres", "persistence", "ddl")

_OPTIONAL_ARCH_DOCS = (
    "docs/architecture/deployment.md",
    "docs/architecture/capacity.md",
    "docs/architecture/failure-analysis.md",
    "docs/architecture/cost.md",
)

_RECORD_PATHS = (FINDINGS_REL, DECISIONS_REL, ASSUMPTIONS_REL, REVIEW_REL)


def _eng(root: Path) -> Path:
    return root / "docs" / "engineering"


def _read_json_file(path: Path) -> tuple[dict | None, str | None]:
    if not path.is_file():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, f"{path.name} is malformed ({exc})"
    if not isinstance(data, dict):
        return None, f"{path.name} must be a JSON object"
    return data, None


def _architecture_keyword_text(root: Path | None, baseline: dict) -> str:
    """Design content used only as a supplementary applicability signal.

    ``reviewScope`` is not dumped here. A flag named ``persistence`` must not
    count as a keyword hit when the value is false.
    """
    chunks = [
        json.dumps(
            {
                "components": baseline.get("components"),
                "dataOwnership": baseline.get("dataOwnership"),
                "interfaces": baseline.get("interfaces"),
                "constraints": baseline.get("constraints"),
            },
            sort_keys=True,
        )
    ]
    if root is not None:
        candidates = [root / rel for rel in (HLD_REL, *_OPTIONAL_ARCH_DOCS)]
        adr = root / "docs" / "architecture" / "adr"
        if adr.is_dir():
            candidates.extend(sorted(adr.rglob("*.md")))
        for path in candidates:
            if path.is_file() and not path.is_symlink():
                chunks.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(chunks).lower()


def _scope_dict(baseline: dict) -> dict:
    scope = baseline.get("reviewScope")
    return scope if isinstance(scope, dict) else {}


def _forced_or_detected(flag: object, detected: bool) -> bool:
    """True forces the reviewer. False does not hide a content hit."""
    if flag is True:
        return True
    return detected


def applicable_reviewers(
    baseline: dict, root: Path | None = None
) -> list[tuple[str, str]]:
    """Reviewers required for this baseline. Architecture review is always required.

    Structured ``reviewScope`` declarations take precedence when they are true.
    Keyword and ownership checks still run, including over the HLD and ADRs, so an
    explicit false cannot silently drop a reviewer the design still needs.
    """
    required = [
        (
            ARCH_REVIEWER,
            "architecture approval always requires architecture-reviewer",
        )
    ]
    scope = _scope_dict(baseline)
    blob = _architecture_keyword_text(root, baseline)
    ownership = baseline.get("dataOwnership")
    if _forced_or_detected(
        scope.get("persistence"),
        bool(ownership) or any(token in blob for token in _DB_TOKENS),
    ):
        required.append(
            (
                DB_REVIEWER,
                "baseline declares data ownership, persistence, or a database",
            )
        )
    if _forced_or_detected(
        scope.get("authenticationOrSensitiveData"),
        any(token in blob for token in _SENSITIVE_TOKENS),
    ):
        required.append((SEC_REVIEWER, "authentication or sensitive data is in scope"))
    if _forced_or_detected(
        scope.get("performanceSensitive"),
        any(token in blob for token in _PERF_TOKENS),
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


def _fingerprint_list_errors(root: Path, entries: object, *, who: str) -> list[str]:
    """Recompute every digest. A supplied hash is accepted only when it matches the file."""
    if not isinstance(entries, list) or not entries:
        return [
            f"{who}: artifactsReviewed must be a non-empty array of "
            "{{path, sha256}} objects (evidenceFormat 2)"
        ]
    errors: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        if isinstance(entry, str):
            errors.append(
                f"{who}: artifactsReviewed entry {entry!r} has no sha256 fingerprint. "
                "v2.0.2 path lists are not valid evidence; re-review the artifact. "
                "Do not invent a hash."
            )
            continue
        if not isinstance(entry, dict):
            errors.append(
                f"{who}: artifactsReviewed entries must be objects with path and sha256"
            )
            continue
        unknown = sorted(set(entry) - {"path", "sha256"})
        if unknown:
            errors.append(
                f"{who}: unsupported fingerprint fields {unknown} "
                "(expected path and sha256 only)"
            )
        rel = entry.get("path")
        recorded = entry.get("sha256")
        if not isinstance(rel, str) or not rel.strip():
            errors.append(f"{who}: fingerprint entry is missing path")
            continue
        if rel in seen:
            errors.append(f"{who}: duplicate artifact fingerprint for {rel}")
            continue
        seen.add(rel)
        if not isinstance(recorded, str) or not SHA256_RE.fullmatch(recorded):
            errors.append(
                f"{who}: malformed or missing sha256 for {rel} "
                "(expected 64 lowercase hex characters). Do not invent a hash."
            )
            continue
        current, err = fingerprint_path(root, rel)
        if err or current is None:
            errors.append(f"{who}: {err or 'fingerprint failed'} for {rel}")
            continue
        if current != recorded:
            errors.append(
                f"{who}: stale fingerprint for {rel} "
                f"(recorded {recorded[:12]}, current {current[:12]}). "
                "Re-run the reviewer on the current file. "
                "The CLI will not rewrite this report."
            )
    return errors


def _reviewer_report_errors(
    root: Path, reviewer: str, report_rel: str, finding_ids: set[str]
) -> list[str]:
    _path, path_err = safe_project_path(root, report_rel)
    if path_err and "missing" not in path_err:
        return [f"reviewer {reviewer}: report path rejected ({path_err})"]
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
    if data.get("evidenceFormat") != EVIDENCE_FORMAT:
        errors.append(
            f"reviewer {reviewer}: report evidenceFormat must be {EVIDENCE_FORMAT} "
            "(content-addressed fingerprints). A v2.0.2 report without fingerprints "
            "must be re-reviewed. Do not invent hashes."
        )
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
    errors.extend(
        _fingerprint_list_errors(
            root, data.get("artifactsReviewed"), who=f"reviewer {reviewer}"
        )
    )
    if reviewer == ARCH_REVIEWER and not errors:
        paths = _fingerprint_paths(data.get("artifactsReviewed"))
        for rel in (HLD_REL, BASELINE_REL):
            if rel not in paths:
                errors.append(
                    f"reviewer {reviewer}: artifactsReviewed is missing {rel}"
                )
    finding_list = data.get("findingIds")
    if not isinstance(finding_list, list):
        errors.append(
            f"reviewer {reviewer}: findingIds must be an array (empty if there were none)"
        )
    else:
        for fid in finding_list:
            if not isinstance(fid, str) or not fid.strip():
                errors.append(
                    f"reviewer {reviewer}: findingIds entries must be strings"
                )
            elif fid not in finding_ids:
                errors.append(
                    f"reviewer {reviewer}: findingId {fid} is not in findings.json"
                )
    return errors


def _fingerprint_paths(entries: object) -> set[str]:
    if not isinstance(entries, list):
        return set()
    paths = set()
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
            paths.add(entry["path"])
    return paths


def _load_exemption_records(root: Path) -> tuple[list[dict], list[str]]:
    path = root / EXEMPTIONS_REL
    if not path.is_file():
        return [], []
    data, err = _read_json_file(path)
    if err or data is None:
        return [], [err or "review-exemptions.json unreadable"]
    errors: list[str] = []
    if data.get("schemaVersion") != 1:
        errors.append("review-exemptions.json schemaVersion must be 1")
    records = data.get("exemptions")
    if not isinstance(records, list):
        return [], errors + ["review-exemptions.json exemptions must be an array"]
    seen: set[str] = set()
    cleaned: list[dict] = []
    for record in records:
        if not isinstance(record, dict):
            errors.append("review exemption record must be an object")
            continue
        eid = record.get("exemptionId")
        if not isinstance(eid, str) or not eid.strip():
            errors.append("review exemption record is missing exemptionId")
            continue
        if eid in seen:
            errors.append(f"duplicate review exemption record {eid}")
        seen.add(eid)
        cleaned.append(record)
    return cleaned, errors


def applicability_scope_sha256(root: Path, baseline: dict) -> str:
    """Digest of the content that decides which reviewers apply.

    Includes the baseline design projection, the HLD, ADRs, and the optional
    architecture documents. Reviewer reports and approval metadata are omitted,
    so finishing a review does not invalidate an exemption, and approving the
    baseline does not either. Adding an ADR that changes the risk signals does.
    """
    from engineering_lib import baseline_design_sha256

    entries = [{"path": BASELINE_REL, "sha256": baseline_design_sha256(baseline)}]
    candidates = [root / HLD_REL, *(root / rel for rel in _OPTIONAL_ARCH_DOCS)]
    adr = root / "docs" / "architecture" / "adr"
    if adr.is_dir():
        candidates.extend(
            sorted(
                path
                for path in adr.rglob("*.md")
                if path.is_file() and not path.is_symlink()
            )
        )
    for path in candidates:
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(root).as_posix()
        digest, err = fingerprint_path(root, rel)
        if digest and not err:
            entries.append({"path": rel, "sha256": digest})
    entries.sort(key=lambda item: item["path"])
    return sha256_hex(canonical_json(entries).encode("utf-8"))


def _baseline_version_and_design(root: Path) -> tuple[str, str, list[str]]:
    path = root / BASELINE_REL
    data, err = _read_json_file(path)
    if err or data is None:
        return "", "", [err or "baseline.json missing"]
    version = str(data.get("version") or "")
    from engineering_lib import baseline_design_sha256

    return version, baseline_design_sha256(data), []


def _exemption_errors(root: Path, entry: dict, baseline: dict) -> list[str]:
    """An exemption counts only when the CLI attestation record matches current design."""
    reviewer = entry.get("reviewer")
    if reviewer == ARCH_REVIEWER:
        return [f"reviewer {ARCH_REVIEWER} cannot be exempted"]
    if reviewer not in KNOWN_REVIEWERS:
        return [f"reviewer {reviewer!r} is not a known reviewer"]
    exemption_id = entry.get("exemptionId")
    if not isinstance(exemption_id, str) or not exemption_id.strip():
        return [
            f"reviewer {reviewer}: exemption requires exemptionId from "
            "attest-review-exemption. A name and reason in JSON are not attestation."
        ]
    records, record_errors = _load_exemption_records(root)
    errors = list(record_errors)
    matches = [
        record for record in records if record.get("exemptionId") == exemption_id
    ]
    if not matches:
        errors.append(
            f"reviewer {reviewer}: no approval record for exemptionId {exemption_id}. "
            "A fabricated id in architecture-review.json is not an exemption."
        )
        return errors
    record = matches[0]
    version, design_sha, version_errors = _baseline_version_and_design(root)
    errors.extend(version_errors)
    hld_sha, hld_err = fingerprint_path(root, HLD_REL)
    if hld_err or not hld_sha:
        errors.append(f"reviewer {reviewer}: exemption cannot be checked ({hld_err})")
    reason = str(entry.get("exemptionReason") or "").strip()
    recorded_reason = str(record.get("reason") or "").strip()
    if len(reason) < 10 or reason != recorded_reason:
        errors.append(
            f"reviewer {reviewer}: exemptionReason must match the attested approval record"
        )
    name_err = validate_human_attestation_name(entry.get("exemptedBy"))
    if name_err or entry.get("exemptedBy") != record.get("approverAttestedName"):
        errors.append(
            f"reviewer {reviewer}: exemptedBy must match the attested approval record "
            f"({name_err or 'name mismatch'})"
        )
    if record.get("reviewer") != reviewer:
        errors.append(
            f"reviewer {reviewer}: approval record is for {record.get('reviewer')!r}"
        )
    if record.get("baselineVersion") != version:
        errors.append(
            f"reviewer {reviewer}: exemption baseline {record.get('baselineVersion')!r} "
            f"does not match current baseline {version!r}"
        )
    if record.get("architectureDesignSha256") != design_sha:
        errors.append(
            f"reviewer {reviewer}: exemption is bound to a different architecture-design "
            "fingerprint. A baseline or review-scope change requires a new attestation."
        )
    scope_sha = applicability_scope_sha256(root, baseline)
    if record.get("applicabilityScopeSha256") != scope_sha:
        errors.append(
            f"reviewer {reviewer}: exemption is bound to a different architecture scope. "
            "A change to the HLD, baseline design, or an ADR requires a new attestation."
        )
    if hld_sha and record.get("hldSha256") != hld_sha:
        errors.append(
            f"reviewer {reviewer}: exemption is bound to a different HLD fingerprint. "
            "Re-attest after the architecture content change."
        )
    expected_phrase = (
        exemption_attestation_phrase(str(reviewer), version) if version else ""
    )
    if record.get("attestationPhrase") != expected_phrase or not expected_phrase:
        errors.append(
            f"reviewer {reviewer}: approval record is missing the exact attestation phrase"
        )
    if record.get("confirmation") != "explicit_attestation_phrase":
        errors.append(f"reviewer {reviewer}: exemption confirmation was not explicit")
    if record.get("identityAuthentication") != "not_performed":
        errors.append(
            f"reviewer {reviewer}: identityAuthentication must be not_performed "
            "(the CLI does not authenticate the person)"
        )
    approvals = _eng(root) / "approvals.md"
    approval_text = approvals.read_text(encoding="utf-8") if approvals.is_file() else ""
    if exemption_id not in approval_text:
        errors.append(
            f"reviewer {reviewer}: exemption {exemption_id} is not recorded in approvals.md"
        )
    applicable = {name for name, _reason in applicable_reviewers(baseline, root)}
    if reviewer not in applicable:
        errors.append(
            f"reviewer {reviewer}: exemption is unnecessary because this reviewer "
            "is not applicable to the current architecture"
        )
    return errors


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


def _finding_reviewer_errors(findings: list[dict], executed: set[str]) -> list[str]:
    errors: list[str] = []
    for finding in findings:
        reviewer = finding.get("reviewer")
        if not reviewer:
            continue
        fid = finding.get("findingId") or "?"
        if reviewer not in executed:
            errors.append(
                f"finding {fid} references reviewer {reviewer} who has no completed "
                "or exempt review record"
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


def _load_baseline(root: Path) -> tuple[dict, list[str]]:
    path = root / BASELINE_REL
    if not path.is_file():
        return {}, ["baseline.json missing"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {}, [f"baseline.json is malformed ({exc})"]
    if not isinstance(data, dict):
        return {}, ["baseline.json must be a JSON object"]
    return data, []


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

    baseline, baseline_errors = _load_baseline(root)
    errors.extend(baseline_errors)

    reviewers = data.get("reviewers")
    if not isinstance(reviewers, list):
        errors.append("architecture review reviewers must be an array")
        reviewers = []

    findings_doc = load_json(_eng(root) / "findings.json")
    findings = findings_doc.get("findings") or []
    finding_ids = {
        item.get("findingId")
        for item in findings
        if isinstance(item, dict) and item.get("findingId")
    }

    by_name: dict[str, dict] = {}
    reviewer_errors: list[str] = []
    any_started = False
    seen_reviewers: set[str] = set()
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
        if name in seen_reviewers:
            reviewer_errors.append(f"reviewer {name}: duplicate reviewer entry")
        seen_reviewers.add(name)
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
                reviewer_errors.extend(
                    _reviewer_report_errors(root, name, report_rel, finding_ids)
                )
        elif status == "exempt":
            reviewer_errors.extend(_exemption_errors(root, entry, baseline))

    for name, reason in applicable_reviewers(baseline, root):
        entry = by_name.get(name)
        if entry is None:
            reviewer_errors.append(
                f"reviewer {name} is required ({reason}) but has no completion record"
            )
        elif entry.get("status") not in ("completed", "exempt"):
            reviewer_errors.append(f"reviewer {name} has not completed ({reason})")

    executed = {
        name
        for name, entry in by_name.items()
        if entry.get("status") in ("completed", "exempt")
    }
    actual_summary = summarize_findings(findings)
    content_errors: list[str] = []
    content_errors.extend(finding_blocker_errors(root, findings))
    content_errors.extend(_decision_blocker_errors(root))
    content_errors.extend(hld_completeness_errors(root, baseline))
    content_errors.extend(_finding_reviewer_errors(findings, executed))

    reviewed = data.get("artifactsReviewed")
    if recorded in ("completed_eligible", "completed_with_blockers") or any(
        entry.get("status") == "completed" for entry in by_name.values()
    ):
        if data.get("evidenceFormat") != EVIDENCE_FORMAT and any(
            entry.get("status") == "completed" for entry in by_name.values()
        ):
            content_errors.append(
                "architecture review evidenceFormat must be 2. "
                "Path-only v2.0.2 records are not valid evidence; re-review. "
                "Do not invent fingerprints."
            )
        content_errors.extend(
            _fingerprint_list_errors(root, reviewed, who="architecture review")
        )
        paths = _fingerprint_paths(reviewed)
        for rel in (HLD_REL, BASELINE_REL):
            if rel not in paths:
                content_errors.append(f"architecture review did not record {rel}")
        for entry in by_name.values():
            if entry.get("status") != "completed":
                continue
            report_rel = entry.get("reportPath")
            if not isinstance(report_rel, str):
                continue
            report, _err = _read_json_file(root / report_rel)
            if not report:
                continue
            for rel in _fingerprint_paths(report.get("artifactsReviewed")):
                if rel not in paths:
                    content_errors.append(
                        f"architecture review artifactsReviewed is missing {rel} "
                        f"from {entry.get('reviewer')}"
                    )
        if recorded in ("completed_eligible", "completed_with_blockers"):
            if not str(data.get("completedAt") or "").strip():
                content_errors.append("architecture review completedAt is required")
            content_errors.extend(_summary_errors(data, actual_summary))

    if reviewer_errors:
        computed = "not_started" if not any_started else "in_progress"
    elif content_errors:
        computed = "completed_with_blockers"
    else:
        computed = "completed_eligible"
        paths = _fingerprint_paths(reviewed)
        if HLD_REL not in paths or BASELINE_REL not in paths:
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


def _is_lld_rel(rel: str) -> bool:
    name = Path(rel).name.lower()
    if not name.endswith(".md"):
        return False
    stem = name[:-3]
    return stem == "lld" or stem.startswith("lld-") or stem.endswith("-lld")


def _completed_report_paths(root: Path) -> tuple[set[str], set[str], list[str]]:
    """Return (reviewed artifact paths, report paths, errors)."""
    review, err = load_review_document(root)
    if review is None:
        return set(), set(), [err or "architecture review record missing"]
    reviewed: set[str] = set()
    reports: set[str] = set()
    errors: list[str] = []
    for entry in review.get("reviewers") or []:
        if not isinstance(entry, dict) or entry.get("status") != "completed":
            continue
        report_rel = entry.get("reportPath")
        if not isinstance(report_rel, str) or not report_rel.strip():
            continue
        reports.add(report_rel)
        report, report_err = _read_json_file(root / report_rel)
        if report_err or report is None:
            continue
        for rel in _fingerprint_paths(report.get("artifactsReviewed")):
            if rel != BASELINE_REL:
                reviewed.add(rel)
    return reviewed, reports, errors


def architecture_snapshot(root: Path) -> tuple[str | None, dict | None, list[str]]:
    """Digest of the architecture that an approval package is allowed to bind.

    Included: baseline design projection, HLD, reviewed architecture artifacts,
    ADRs and deployment/capacity documents when present, findings, decisions,
    assumptions, the architecture-review record, reviewer reports, and exemption
    records when that file exists.

    Excluded: this digest's approval package, approval-journal, approvals.md,
    project-state operational fields, and baseline approval metadata. Hashing
    those would make approval invalidate the snapshot it just approved.
    """
    errors: list[str] = []
    reviewed, report_paths, review_errors = _completed_report_paths(root)
    errors.extend(review_errors)
    paths: set[str] = set(reviewed)
    paths.add(HLD_REL)
    for rel in _OPTIONAL_ARCH_DOCS:
        if (root / rel).is_file():
            paths.add(rel)
    adr = root / "docs" / "architecture" / "adr"
    if adr.is_dir():
        for path in sorted(adr.rglob("*.md")):
            if path.is_file() and not path.is_symlink():
                paths.add(path.relative_to(root).as_posix())
    registry_path = _eng(root) / "artifact-dependencies.json"
    if registry_path.is_file():
        registry, reg_err = _read_json_file(registry_path)
        if reg_err or registry is None:
            errors.append(reg_err or "artifact registry unreadable")
        else:
            for artifact in registry.get("artifacts") or []:
                if not isinstance(artifact, dict):
                    continue
                rel = artifact.get("path")
                if not isinstance(rel, str) or not rel.startswith("docs/architecture/"):
                    continue
                if rel == BASELINE_REL or rel in report_paths:
                    continue
                if _is_lld_rel(rel) and rel not in reviewed:
                    continue
                if (root / rel).is_file():
                    paths.add(rel)
                elif artifact.get("status") in ("review", "approved"):
                    errors.append(
                        f"approval snapshot is missing registry artifact {rel} "
                        f"({artifact.get('artifactId')})"
                    )
    paths -= report_paths
    paths.discard(PACKAGE_REL)
    paths.discard(JOURNAL_REL)
    paths.discard(BASELINE_REL)

    artifacts: list[dict[str, str]] = []
    for rel in sorted(paths):
        if rel in (PACKAGE_REL, JOURNAL_REL, "docs/engineering/approvals.md"):
            errors.append(f"approval snapshot must not include mutable record {rel}")
            continue
        digest, err = fingerprint_path(root, rel)
        if err or digest is None:
            errors.append(f"approval snapshot: {err or rel}")
            continue
        artifacts.append({"path": rel, "sha256": digest})

    baseline, baseline_errors = _load_baseline(root)
    errors.extend(baseline_errors)
    from engineering_lib import baseline_design_sha256

    design_sha = baseline_design_sha256(baseline) if baseline else ""

    record_paths = list(_RECORD_PATHS)
    if (root / EXEMPTIONS_REL).is_file():
        record_paths.append(EXEMPTIONS_REL)
    record_paths.extend(sorted(report_paths))
    records: list[dict[str, str]] = []
    for rel in sorted(set(record_paths)):
        if rel in (PACKAGE_REL, JOURNAL_REL):
            errors.append(f"approval snapshot must not include {rel}")
            continue
        digest, err = fingerprint_path(root, rel)
        if err or digest is None:
            errors.append(f"approval snapshot record {rel}: {err or 'missing'}")
            continue
        records.append({"path": rel, "sha256": digest})

    if errors:
        return None, None, errors
    manifest = {
        "evidenceFormat": EVIDENCE_FORMAT,
        "baselineDesignSha256": design_sha,
        "artifacts": artifacts,
        "records": records,
    }
    digest = sha256_hex(canonical_json(manifest).encode("utf-8"))
    return digest, manifest, []


def _snapshot_diff(recorded: dict, current: dict) -> list[str]:
    errors: list[str] = []
    if recorded.get("baselineDesignSha256") != current.get("baselineDesignSha256"):
        errors.append(
            "baseline design projection changed after the approval package was written "
            "(approval metadata is excluded; this is an architecture change)"
        )

    def index(manifest: dict, key: str) -> dict[str, str]:
        rows = manifest.get(key)
        if not isinstance(rows, list):
            return {}
        found = {}
        for row in rows:
            if isinstance(row, dict) and isinstance(row.get("path"), str):
                found[row["path"]] = str(row.get("sha256") or "")
        return found

    for key in ("artifacts", "records"):
        recorded_rows = index(recorded, key)
        current_rows = index(current, key)
        for path in sorted(set(recorded_rows) | set(current_rows)):
            if path not in current_rows:
                errors.append(f"stale approval snapshot; artifact removed: {path}")
            elif path not in recorded_rows:
                errors.append(
                    f"stale approval snapshot; {path} is not in the recorded snapshot"
                )
            elif recorded_rows[path] != current_rows[path]:
                errors.append(
                    f"stale approval snapshot for {path} "
                    f"(recorded {recorded_rows[path][:12]}, current {current_rows[path][:12]}). "
                    "Re-run the affected review and regenerate the approval package."
                )
    return errors


def _downstream_notes(root: Path, stale_paths: list[str]) -> list[str]:
    if not stale_paths:
        return []
    registry_path = _eng(root) / "artifact-dependencies.json"
    if not registry_path.is_file():
        return []
    registry, err = _read_json_file(registry_path)
    if err or registry is None:
        return []
    by_path = {}
    for artifact in registry.get("artifacts") or []:
        if isinstance(artifact, dict) and isinstance(artifact.get("path"), str):
            by_path[artifact["path"]] = artifact.get("artifactId")
    notes = []
    changed_ids = {by_path[path] for path in stale_paths if path in by_path}
    for artifact in registry.get("artifacts") or []:
        if not isinstance(artifact, dict):
            continue
        deps = set(artifact.get("dependencies") or [])
        if deps & changed_ids:
            notes.append(
                f"downstream artifact {artifact.get('artifactId')} requires review "
                f"because {', '.join(sorted(deps & changed_ids))} changed after approval"
            )
    return notes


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
    if package.get("evidenceFormat") != EVIDENCE_FORMAT:
        errors.append(
            "architecture approval package evidenceFormat must be 2 "
            "(architectureSnapshotSha256). A package without a snapshot digest "
            "is not valid v2.0.3 evidence."
        )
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
    recorded_digest = package.get("architectureSnapshotSha256")
    recorded_manifest = package.get("snapshot")
    if not isinstance(recorded_digest, str) or not SHA256_RE.fullmatch(recorded_digest):
        errors.append(
            "architecture approval package architectureSnapshotSha256 is missing "
            "or malformed. Do not invent a digest."
        )
    elif not isinstance(recorded_manifest, dict):
        errors.append("architecture approval package snapshot manifest is missing")
    else:
        expected = sha256_hex(canonical_json(recorded_manifest).encode("utf-8"))
        if expected != recorded_digest:
            errors.append(
                "architecture approval package architectureSnapshotSha256 does not "
                "match its snapshot manifest"
            )
    current_digest, current_manifest, snap_errors = architecture_snapshot(root)
    errors.extend(snap_errors)
    if (
        current_digest
        and current_manifest
        and isinstance(recorded_digest, str)
        and isinstance(recorded_manifest, dict)
        and recorded_digest != current_digest
    ):
        diff = _snapshot_diff(recorded_manifest, current_manifest)
        errors.append(
            "architecture approval package snapshot does not match the current "
            f"architecture (recorded {recorded_digest[:12]}, current {current_digest[:12]}). "
            "Regenerate the package after re-review. The CLI will not refresh it."
        )
        errors.extend(diff)
        stale_paths = [
            line.split(" for ", 1)[1].split(" ", 1)[0]
            for line in diff
            if line.startswith("stale approval snapshot for ")
        ]
        errors.extend(_downstream_notes(root, stale_paths))
    return errors


def build_approval_package(
    root: Path, *, recommendation: str, risks: list[str] | None = None
) -> tuple[dict | None, list[str]]:
    """Build a package bound to the current snapshot. Does not rewrite reviewer reports."""
    digest, manifest, errors = architecture_snapshot(root)
    if errors or digest is None or manifest is None:
        return None, errors or ["architecture snapshot could not be computed"]
    baseline, baseline_errors = _load_baseline(root)
    if baseline_errors:
        return None, baseline_errors
    state = load_json(_eng(root) / "project-state.json")
    package = {
        "schemaVersion": 1,
        "evidenceFormat": EVIDENCE_FORMAT,
        "baselineVersion": baseline.get("version"),
        "architectureSnapshotSha256": digest,
        "snapshot": manifest,
        "recommendation": recommendation,
        "reviewStatus": "completed_eligible",
        "outstandingDecisions": list(state.get("outstandingHumanDecisions") or []),
        "risks": list(risks or []),
    }
    return package, []


def approval_attestation_errors(
    baseline: dict, current_snapshot: str | None
) -> list[str]:
    attestation = baseline.get("approvalAttestation")
    if not isinstance(attestation, dict):
        return [
            "baseline approvalAttestation is missing "
            "(explicit attestation metadata is required)"
        ]
    errors: list[str] = []
    if attestation.get("identityAuthentication") != "not_performed":
        errors.append(
            "baseline approvalAttestation.identityAuthentication must be not_performed. "
            "The CLI does not authenticate the approver."
        )
    if attestation.get("confirmation") != "explicit_attestation_phrase":
        errors.append(
            "baseline approvalAttestation.confirmation must be explicit_attestation_phrase"
        )
    name_err = validate_human_attestation_name(attestation.get("approverAttestedName"))
    if name_err:
        errors.append(f"baseline approvalAttestation.approverAttestedName: {name_err}")
    elif attestation.get("approverAttestedName") != baseline.get("approvedBy"):
        errors.append(
            "baseline approvedBy does not match approvalAttestation.approverAttestedName"
        )
    recorded = attestation.get("architectureSnapshotSha256")
    if not isinstance(recorded, str) or not SHA256_RE.fullmatch(recorded):
        errors.append(
            "baseline approvalAttestation.architectureSnapshotSha256 is missing or malformed. "
            "v2.0.2 approvals without a snapshot digest are not valid v2.0.3 evidence. "
            "Re-approve. Do not invent a digest."
        )
    elif current_snapshot and recorded != current_snapshot:
        errors.append(
            "baseline approval is bound to architecture snapshot "
            f"{recorded[:12]} but the current snapshot is {current_snapshot[:12]}. "
            "The previous approval does not cover this architecture."
        )
    return errors


def validate_approved_architecture_evidence(root: Path) -> list[str]:
    """Fail closed when a later lifecycle phase lacks current approval evidence.

    This is consistency validation. It does not make manual JSON edits impossible.
    It rejects missing, stale, or contradictory evidence so the project cannot
    claim an approved architecture for a snapshot that was not reviewed.
    """
    errors: list[str] = []
    assessment = assess_architecture_review(root)
    if not assessment["eligible"]:
        errors.extend(assessment["errors"])
        if not assessment["errors"]:
            errors.append("architecture review evidence is not eligible")

    baseline, baseline_errors = _load_baseline(root)
    errors.extend(baseline_errors)
    version = str(baseline.get("version") or "")
    errors.extend(approval_package_errors(root, version))

    state_path = _eng(root) / "project-state.json"
    state_version = None
    if state_path.is_file():
        try:
            state_version = json.loads(state_path.read_text(encoding="utf-8")).get(
                "architectureBaselineVersion"
            )
        except json.JSONDecodeError as exc:
            errors.append(f"project-state.json is malformed ({exc})")
    if baseline.get("status") != "approved":
        errors.append(
            "approved architecture evidence requires baseline.json status approved"
        )
    if not state_version:
        errors.append(
            "approved architecture evidence requires architectureBaselineVersion in project-state"
        )
    elif baseline.get("version") != state_version:
        errors.append(
            f"baseline version {baseline.get('version')!r} does not match "
            f"architectureBaselineVersion {state_version!r}"
        )
    if not str(baseline.get("approvedBy") or "").strip():
        errors.append("approved architecture evidence requires an attested approvedBy")
    if not str(baseline.get("approvedAt") or "").strip():
        errors.append("approved architecture evidence requires approvedAt")
    approval_id = baseline.get("approvalId")
    if not isinstance(approval_id, str) or not approval_id.strip():
        errors.append("approved architecture evidence requires approvalId")

    current_snapshot, _manifest, snap_errors = architecture_snapshot(root)
    if snap_errors and not any("approval snapshot" in item for item in errors):
        errors.extend(snap_errors)
    errors.extend(approval_attestation_errors(baseline, current_snapshot))

    approvals = _eng(root) / "approvals.md"
    approval_text = approvals.read_text(encoding="utf-8") if approvals.is_file() else ""
    if (
        isinstance(approval_id, str)
        and approval_id
        and approval_id not in approval_text
    ):
        errors.append(
            f"approval audit record {approval_id} is missing from approvals.md"
        )
    if (
        isinstance(current_snapshot, str)
        and current_snapshot
        and f"snapshot={current_snapshot}" not in approval_text
    ):
        errors.append(
            "approvals.md has no audit row for the current architecture snapshot. "
            "An earlier approval does not cover changed architecture content."
        )
    journal = root / JOURNAL_REL
    if journal.exists():
        errors.append(
            "approval journal exists; the approval is incomplete and must be recovered "
            "before this lifecycle phase is valid"
        )
    return errors


def validate_architecture_review_document(root: Path) -> list[str]:
    """Structural check used by validate --target all.

    Phases that claim an approved architecture are checked by
    ``validate_approved_architecture_evidence`` from lifecycle validation, including
    when the review status was left at ``not_started``.
    """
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
    if phase in APPROVED_EVIDENCE_PHASES:
        return []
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
    else:
        seen: set[str] = set()
        for entry in data["reviewers"]:
            if isinstance(entry, dict) and isinstance(entry.get("reviewer"), str):
                if entry["reviewer"] in seen:
                    errors.append(
                        f"reviewer {entry['reviewer']}: duplicate reviewer entry"
                    )
                seen.add(entry["reviewer"])
    summary = data.get("findingsSummary")
    if summary is not None and not isinstance(summary, dict):
        errors.append("architecture-review.json findingsSummary must be an object")
    if data.get("status") == "completed_eligible":
        assessment = assess_architecture_review(root)
        if not assessment["eligible"]:
            errors.extend(assessment["errors"])
    return errors


def _exemption_id(
    reviewer: str, version: str, design_sha: str, hld_sha: str, scope_sha: str
) -> str:
    return (
        f"REVIEW-EXEMPTION-{reviewer}-{version}-"
        f"{design_sha[:12]}-{hld_sha[:12]}-{scope_sha[:12]}"
    )


def attest_review_exemption(
    root: Path,
    *,
    reviewer: str,
    approver: str,
    reason: str,
    attest: str | None,
) -> tuple[bool, str, bool]:
    """Record an explicit reviewer exemption. Returns (ok, message, idempotent).

    The offline CLI does not authenticate ``approver``. There is no ``--yes`` bypass.
    Editing architecture-review.json alone cannot create a valid exemption.
    """
    name_err = validate_human_attestation_name(approver)
    if name_err:
        return False, name_err, False
    approver = approver.strip()
    reviewer = reviewer.strip()
    if reviewer == ARCH_REVIEWER:
        return False, f"reviewer {ARCH_REVIEWER} cannot be exempted", False
    if reviewer not in KNOWN_REVIEWERS:
        return False, f"reviewer {reviewer!r} is not a known reviewer", False
    reason_text = str(reason or "").strip()
    if not reason_text:
        return False, "exemption reason is required", False
    if len(reason_text) < 10:
        return (
            False,
            "exemption reason must explain why this review does not apply",
            False,
        )

    baseline, baseline_errors = _load_baseline(root)
    if baseline_errors:
        return False, "; ".join(baseline_errors), False
    version = str(baseline.get("version") or "")
    if not version or version == "0.0.0":
        return (
            False,
            "baseline version must be set above 0.0.0 before an exemption",
            False,
        )
    applicable = {name: why for name, why in applicable_reviewers(baseline, root)}
    if reviewer not in applicable:
        return (
            False,
            f"reviewer {reviewer} is not applicable ({applicable.get(reviewer, 'no scope signal')}). "
            "An exemption is only for a reviewer the architecture would otherwise require.",
            False,
        )
    from engineering_lib import baseline_design_sha256

    design_sha = baseline_design_sha256(baseline)
    hld_sha, hld_err = fingerprint_path(root, HLD_REL)
    if hld_err or not hld_sha:
        return False, hld_err or "HLD missing", False
    scope_sha = applicability_scope_sha256(root, baseline)
    expected = exemption_attestation_phrase(reviewer, version)
    if attest != expected:
        return (
            False,
            "explicit human attestation required. This CLI does not authenticate identity "
            f"and will not infer consent. Pass --attest exactly: {expected}",
            False,
        )

    exemption_id = _exemption_id(reviewer, version, design_sha, hld_sha, scope_sha)
    records, record_errors = _load_exemption_records(root)
    if record_errors:
        return False, "; ".join(record_errors), False
    existing = next(
        (item for item in records if item.get("exemptionId") == exemption_id), None
    )
    approvals_path = _eng(root) / "approvals.md"
    before = (
        approvals_path.read_text(encoding="utf-8") if approvals_path.is_file() else None
    )
    already_audited = bool(before and exemption_id in before and existing)
    if (
        existing
        and existing.get("approverAttestedName") == approver
        and existing.get("reason") == reason_text
        and already_audited
    ):
        _point_review_at_exemption(
            root,
            reviewer=reviewer,
            exemption_id=exemption_id,
            reason=reason_text,
            approver=approver,
        )
        return True, f"exemption {exemption_id} already recorded for {approver}", True
    if existing and existing.get("approverAttestedName") != approver:
        return (
            False,
            f"exemption {exemption_id} was attested by {existing.get('approverAttestedName')!r}",
            False,
        )

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    record = {
        "exemptionId": exemption_id,
        "reviewer": reviewer,
        "baselineVersion": version,
        "architectureDesignSha256": design_sha,
        "hldSha256": hld_sha,
        "applicabilityScopeSha256": scope_sha,
        "approverAttestedName": approver,
        "reason": reason_text,
        "at": existing.get("at") if existing else now,
        "confirmation": "explicit_attestation_phrase",
        "attestationPhrase": expected,
        "identityAuthentication": "not_performed",
    }
    if existing is None:
        records.append(record)
    else:
        records = [
            record if item.get("exemptionId") == exemption_id else item
            for item in records
        ]
    atomic_write_json(
        root / EXEMPTIONS_REL,
        {"schemaVersion": 1, "exemptions": records},
    )
    row = (
        f"| {record['at']} | {exemption_id} | exempt reviewer {reviewer} "
        f"baseline {version} | {approver} | attested via attest-review-exemption; "
        "identity not authenticated |\n"
    )
    atomic_write_text(approvals_path, render_approvals_document(before, row))
    _point_review_at_exemption(
        root,
        reviewer=reviewer,
        exemption_id=exemption_id,
        reason=reason_text,
        approver=approver,
    )
    return True, f"exemption {exemption_id} recorded for {reviewer}", False


def _point_review_at_exemption(
    root: Path,
    *,
    reviewer: str,
    exemption_id: str,
    reason: str,
    approver: str,
) -> None:
    data, _err = load_review_document(root)
    if data is None:
        data = {
            "schemaVersion": 1,
            "status": "not_started",
            "completedAt": None,
            "artifactsReviewed": [],
            "reviewers": [],
            "findingsSummary": {
                "total": 0,
                "openCritical": 0,
                "openHigh": 0,
                "acceptedHigh": 0,
            },
        }
    reviewers = [item for item in data.get("reviewers") or [] if isinstance(item, dict)]
    reviewers = [item for item in reviewers if item.get("reviewer") != reviewer]
    reviewers.append(
        {
            "reviewer": reviewer,
            "status": "exempt",
            "exemptionId": exemption_id,
            "exemptionReason": reason,
            "exemptedBy": approver,
        }
    )
    data["reviewers"] = reviewers
    data["schemaVersion"] = 1
    atomic_write_json(root / REVIEW_REL, data)
