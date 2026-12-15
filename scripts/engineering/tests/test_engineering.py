#!/usr/bin/env python3
"""Unit tests for engineering state validation (stdlib unittest)."""

from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts" / "engineering"))

from architecture_review import summarize_findings  # noqa: E402
from baseline_approve import approve_baseline  # noqa: E402
from cli import main  # noqa: E402
from engineering_lib import (  # noqa: E402
    analyze_impact,
    validate_all,
    validate_experience_index,
    validate_phase_transition,
)
from lld_validate import validate_lld  # noqa: E402

ATTEST = "APPROVE BASELINE 1.0.0"
HLD_REL = "docs/architecture/hld.md"
BASELINE_REL = "docs/architecture/baseline/baseline.json"


def _copy_engineering_scaffold(dest: Path) -> None:
    for rel in (
        "docs/engineering/project-state.json",
        "docs/engineering/decisions.json",
        "docs/engineering/assumptions.json",
        "docs/engineering/artifact-dependencies.json",
        "docs/engineering/findings.json",
        "docs/engineering/architecture-review.json",
        "docs/architecture/baseline/baseline.json",
    ):
        src = REPO / rel
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, out)


def _ready_baseline(tmp: Path) -> None:
    bl = json.loads((tmp / "docs/architecture/baseline/baseline.json").read_text())
    bl["version"] = "1.0.0"
    bl["components"] = [
        {"componentId": "timeline-service", "responsibility": "Feed read path"},
        {"componentId": "post-service", "responsibility": "Posts"},
    ]
    bl["dataOwnership"] = [
        {"entity": "FeedItem", "ownerComponentId": "timeline-service"}
    ]
    bl["status"] = "draft"
    (tmp / "docs/architecture/baseline/baseline.json").write_text(
        json.dumps(bl, indent=2) + "\n"
    )


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _install_completed_review(
    tmp: Path,
    *,
    findings: list | None = None,
    outstanding: list | None = None,
    phase: str = "INTERNAL_REVIEW",
) -> None:
    """Review package whose evidence can satisfy baseline approval."""
    findings = findings or []
    outstanding = outstanding or []
    hld = (
        "# High-level design\n\n"
        "timeline-service owns the read path and FeedItem records. "
        "post-service owns post creation. "
        "This section records boundaries, interfaces, data ownership, and failure "
        "behavior so independent reviewers can assess the baseline without guessing.\n"
    )
    (tmp / "docs/architecture").mkdir(parents=True, exist_ok=True)
    (tmp / HLD_REL).write_text(hld, encoding="utf-8")

    reg_path = tmp / "docs/engineering/artifact-dependencies.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    if not any(item.get("artifactId") == "HLD" for item in reg.get("artifacts", [])):
        reg["artifacts"].append(
            {
                "artifactId": "HLD",
                "path": HLD_REL,
                "version": "1.0.0",
                "status": "review",
                "dependencies": ["PRD"],
                "upstreamVersions": {"PRD": "0.0.0"},
                "requirementRefs": [],
                "adrRefs": [],
                "baselineVersion": "1.0.0",
            }
        )
        _write_json(reg_path, reg)

    finding_ids = [item["findingId"] for item in findings if item.get("findingId")]
    reviewed = [HLD_REL, BASELINE_REL]
    for reviewer in ("architecture-reviewer", "database-reviewer"):
        _write_json(
            tmp / "docs/engineering/reviews" / f"{reviewer}.json",
            {
                "schemaVersion": 1,
                "reviewer": reviewer,
                "status": "completed",
                "completedAt": "2026-12-15T12:00:00+00:00",
                "method": "independent-reviewer-agent",
                "checklistCompleted": True,
                "artifactsReviewed": reviewed,
                "findingIds": finding_ids,
            },
        )
    summary = summarize_findings(findings)
    _write_json(
        tmp / "docs/engineering/architecture-review.json",
        {
            "schemaVersion": 1,
            "status": "completed_eligible",
            "completedAt": "2026-12-15T12:05:00+00:00",
            "artifactsReviewed": reviewed,
            "reviewers": [
                {
                    "reviewer": "architecture-reviewer",
                    "status": "completed",
                    "reportPath": "docs/engineering/reviews/architecture-reviewer.json",
                },
                {
                    "reviewer": "database-reviewer",
                    "status": "completed",
                    "reportPath": "docs/engineering/reviews/database-reviewer.json",
                },
            ],
            "findingsSummary": summary,
        },
    )
    _write_json(
        tmp / "docs/engineering/findings.json",
        {"schemaVersion": 1, "findings": findings},
    )
    state_path = tmp / "docs/engineering/project-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["lifecycle"]["phase"] = phase
    state["lifecycle"]["status"] = "in_progress"
    state["outstandingHumanDecisions"] = outstanding
    _write_json(state_path, state)
    _write_json(
        tmp / "docs/engineering/architecture-approval-package.json",
        {
            "schemaVersion": 1,
            "baselineVersion": "1.0.0",
            "recommendation": "Adopt the modular baseline described in the HLD.",
            "reviewStatus": "completed_eligible",
            "outstandingDecisions": outstanding,
            "risks": [],
        },
    )
    accepted = [
        item["findingId"]
        for item in findings
        if item.get("severity") == "high"
        and item.get("remediationStatus") == "accepted"
    ]
    if accepted:
        lines = [
            "# Engineering approvals\n",
            "| Date (UTC) | ID | Scope | Approver | Notes |\n",
            "|---|---|---|---|---|\n",
        ]
        for fid in accepted:
            lines.append(
                f"| 2026-12-15T12:00:00+00:00 | {fid} | accept high finding | "
                "Jane Engineer | residual risk accepted for this baseline |\n"
            )
        (tmp / "docs/engineering/approvals.md").write_text(
            "".join(lines), encoding="utf-8"
        )


def _cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def _set_phase(tmp: Path, phase: str) -> None:
    path = tmp / "docs/engineering/project-state.json"
    state = json.loads(path.read_text(encoding="utf-8"))
    state["lifecycle"]["phase"] = phase
    _write_json(path, state)


class EngineeringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="eng-test-"))
        _copy_engineering_scaffold(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_valid_scaffold_passes(self) -> None:
        errs = validate_all(self.tmp, REPO)
        self.assertEqual(errs, [], errs)

    def test_invalid_phase_rejected(self) -> None:
        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text())
        state["lifecycle"]["phase"] = "NOT_A_PHASE"
        state_path.write_text(json.dumps(state))
        errs = validate_all(self.tmp, None)
        self.assertTrue(any("unknown phase" in e for e in errs))

    def test_transition_adjacent_ok(self) -> None:
        err = validate_phase_transition(
            self.tmp, "DISCOVERY", "REQUIREMENTS_DRAFT", force=False
        )
        self.assertIsNone(err)

    def test_transition_force_cannot_bypass_implementation(self) -> None:
        err = validate_phase_transition(
            self.tmp, "DISCOVERY", "IMPLEMENTATION", force=True
        )
        self.assertIsNotNone(err)
        self.assertIn("preconditions", err or "")

    def test_transition_complete_requires_readiness(self) -> None:
        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text())
        state["lifecycle"]["phase"] = "PRODUCTION_READINESS"
        state_path.write_text(json.dumps(state))
        err = validate_phase_transition(
            self.tmp, "PRODUCTION_READINESS", "COMPLETE", force=False
        )
        self.assertIsNotNone(err)

    def test_duplicate_decision_id(self) -> None:
        dec_path = self.tmp / "docs/engineering/decisions.json"
        dec = json.loads(dec_path.read_text())
        dec["decisions"] = [
            {"decisionId": "DEC-1", "authority": "AUTONOMOUS", "status": "accepted"},
            {"decisionId": "DEC-1", "authority": "AUTONOMOUS", "status": "proposed"},
        ]
        dec_path.write_text(json.dumps(dec))
        errs = validate_all(self.tmp, None)
        self.assertTrue(any("duplicate" in e for e in errs))

    def test_broken_artifact_dependency(self) -> None:
        reg_path = self.tmp / "docs/engineering/artifact-dependencies.json"
        reg = json.loads(reg_path.read_text())
        reg["artifacts"].append(
            {
                "artifactId": "HLD",
                "path": "docs/architecture/hld.md",
                "version": "1.0.0",
                "status": "draft",
                "dependencies": ["MISSING"],
                "upstreamVersions": {},
                "requirementRefs": [],
                "adrRefs": [],
                "baselineVersion": None,
            }
        )
        reg_path.write_text(json.dumps(reg))
        errs = validate_all(self.tmp, None)
        self.assertTrue(
            any("broken dependency" in e or "unknown dependency" in e for e in errs)
        )

    def test_impact_linear_chain(self) -> None:
        reg_path = self.tmp / "docs/engineering/artifact-dependencies.json"
        reg = {
            "schemaVersion": 1,
            "artifacts": [
                {
                    "artifactId": "PRD",
                    "path": "docs/product/PRD.md",
                    "version": "2.0.0",
                    "status": "approved",
                    "dependencies": [],
                    "upstreamVersions": {},
                    "requirementRefs": [],
                    "adrRefs": [],
                    "baselineVersion": None,
                },
                {
                    "artifactId": "HLD",
                    "path": "docs/architecture/hld.md",
                    "version": "1.0.0",
                    "status": "approved",
                    "dependencies": ["PRD"],
                    "upstreamVersions": {"PRD": "1.0.0"},
                    "requirementRefs": [],
                    "adrRefs": [],
                    "baselineVersion": "1.0.0",
                },
                {
                    "artifactId": "LLD-FEED",
                    "path": "docs/architecture/lld-feed.md",
                    "version": "1.0.0",
                    "status": "approved",
                    "dependencies": ["HLD"],
                    "upstreamVersions": {"HLD": "1.0.0"},
                    "requirementRefs": [],
                    "adrRefs": [],
                    "baselineVersion": "1.0.0",
                },
            ],
        }
        reg_path.write_text(json.dumps(reg))
        report, errs = analyze_impact(self.tmp, "HLD", upstream_id="PRD")
        self.assertEqual(errs, [])
        by_id = {r["artifactId"]: r for r in report}
        self.assertEqual(by_id["HLD"]["classification"], "REQUIRES_UPDATE")
        self.assertEqual(by_id["LLD-FEED"]["classification"], "NEEDS_REVIEW")

    def test_impact_cycle_detected(self) -> None:
        reg_path = self.tmp / "docs/engineering/artifact-dependencies.json"
        reg_path.write_text(
            json.dumps(
                {
                    "schemaVersion": 1,
                    "artifacts": [
                        {
                            "artifactId": "A",
                            "version": "1.0.0",
                            "status": "draft",
                            "dependencies": ["B"],
                            "upstreamVersions": {},
                            "path": "a",
                        },
                        {
                            "artifactId": "B",
                            "version": "1.0.0",
                            "status": "draft",
                            "dependencies": ["A"],
                            "upstreamVersions": {},
                            "path": "b",
                        },
                    ],
                }
            )
        )
        report, errs = analyze_impact(self.tmp, "A", upstream_id=None)
        self.assertTrue(errs)
        self.assertTrue(any("cycle" in e for e in errs) or report)

    def test_lld_positive_validation(self) -> None:
        _ready_baseline(self.tmp)
        arch = self.tmp / "docs/architecture"
        arch.mkdir(parents=True, exist_ok=True)
        (arch / "lld-timeline.md").write_text(
            '---\n{"componentId":"timeline-service","baselineVersion":"1.0.0","ownsEntities":["FeedItem"]}\n---\n\n# LLD\n',
            encoding="utf-8",
        )
        errs = validate_lld(self.tmp)
        self.assertEqual(errs, [], errs)

    def test_lld_unknown_component(self) -> None:
        _ready_baseline(self.tmp)
        arch = self.tmp / "docs/architecture"
        (arch / "lld-bad.md").write_text(
            '---\n{"componentId":"missing-service","baselineVersion":"1.0.0","ownsEntities":[]}\n---\n',
            encoding="utf-8",
        )
        errs = validate_lld(self.tmp)
        self.assertTrue(any("unknown componentId" in e for e in errs))


class BaselineApprovalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="eng-approve-"))
        _copy_engineering_scaffold(self.tmp)
        _ready_baseline(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _approve(self, *extra: str) -> tuple[int, str, str]:
        return _cli(
            [
                "approve-baseline",
                "--project",
                str(self.tmp),
                "--approver",
                "Jane Engineer",
                *extra,
            ]
        )

    def test_rejects_ai_approver(self) -> None:
        code, _out, err = self._approve("--attest", ATTEST)
        # approver is Jane here; the AI rejection is a direct call below
        ok, msg, _dup = approve_baseline(self.tmp, approver="claude", attest=ATTEST)
        self.assertFalse(ok)
        self.assertIn("not authorized", msg)
        self.assertNotEqual(code, 0)
        self.assertIn("DISCOVERY", err)

    def test_approval_from_discovery_rejected(self) -> None:
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("not allowed from phase DISCOVERY", err)
        baseline = json.loads((self.tmp / BASELINE_REL).read_text(encoding="utf-8"))
        self.assertEqual(baseline["status"], "draft")

    def test_approval_from_requirements_draft_rejected(self) -> None:
        _set_phase(self.tmp, "REQUIREMENTS_DRAFT")
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("not allowed from phase REQUIREMENTS_DRAFT", err)

    def test_approval_from_unreviewed_architecture_draft_rejected(self) -> None:
        _set_phase(self.tmp, "ARCHITECTURE_DRAFT")
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("not allowed from phase ARCHITECTURE_DRAFT", err)

    def test_empty_findings_are_not_review_evidence(self) -> None:
        _set_phase(self.tmp, "INTERNAL_REVIEW")
        (self.tmp / "docs/engineering/architecture-review.json").unlink()
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("empty findings file is not review evidence", err)

    def test_summary_only_review_is_not_completion(self) -> None:
        _set_phase(self.tmp, "INTERNAL_REVIEW")
        _write_json(
            self.tmp / "docs/engineering/architecture-review.json",
            {
                "schemaVersion": 1,
                "status": "completed_eligible",
                "summary": "Looks good.",
                "reviewers": [],
                "findingsSummary": {
                    "total": 0,
                    "openCritical": 0,
                    "openHigh": 0,
                    "acceptedHigh": 0,
                },
            },
        )
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("not supported by reviewer evidence", err)
        self.assertIn("generated summary is not completion", err)

    def test_incomplete_reviewer_execution_blocks_approval(self) -> None:
        _install_completed_review(self.tmp)
        review = json.loads(
            (self.tmp / "docs/engineering/architecture-review.json").read_text(
                encoding="utf-8"
            )
        )
        review["reviewers"] = [
            item
            for item in review["reviewers"]
            if item["reviewer"] == "architecture-reviewer"
        ]
        _write_json(self.tmp / "docs/engineering/architecture-review.json", review)
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("database-reviewer", err)
        self.assertIn("in progress", err)

    def test_unresolved_critical_finding_blocks_approval(self) -> None:
        _install_completed_review(
            self.tmp,
            findings=[
                {
                    "findingId": "FIND-1",
                    "severity": "critical",
                    "remediationStatus": "open",
                }
            ],
        )
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("FIND-1", err)
        self.assertIn("critical", err)

    def test_unresolved_high_finding_blocks_until_human_acceptance(self) -> None:
        _install_completed_review(
            self.tmp,
            findings=[
                {"findingId": "FIND-2", "severity": "high", "remediationStatus": "open"}
            ],
        )
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("FIND-2", err)
        self.assertIn("high", err)

        _install_completed_review(
            self.tmp,
            findings=[
                {
                    "findingId": "FIND-2",
                    "severity": "high",
                    "remediationStatus": "accepted",
                    "acceptance": {
                        "acceptedBy": "Jane Engineer",
                        "acceptedAt": "2026-12-15T12:00:00+00:00",
                        "reason": "Residual risk is acceptable for the first release.",
                    },
                }
            ],
        )
        code, out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 0, err)
        self.assertIn("approved by Jane Engineer", out)

    def test_outstanding_human_decision_blocks_approval(self) -> None:
        _install_completed_review(self.tmp, outstanding=["DEC-1"])
        dec_path = self.tmp / "docs/engineering/decisions.json"
        dec = json.loads(dec_path.read_text(encoding="utf-8"))
        dec["decisions"] = [
            {
                "decisionId": "DEC-1",
                "authority": "HUMAN_APPROVAL_REQUIRED",
                "status": "proposed",
            }
        ]
        _write_json(dec_path, dec)
        code, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 1)
        self.assertIn("outstanding human decision DEC-1", err)

    def test_completed_review_allows_explicit_human_approval(self) -> None:
        _install_completed_review(self.tmp)
        code, out, err = self._approve("--attest", ATTEST)
        self.assertEqual(code, 0, err)
        self.assertIn("approved by Jane Engineer", out)
        baseline = json.loads((self.tmp / BASELINE_REL).read_text(encoding="utf-8"))
        self.assertEqual(baseline["status"], "approved")
        self.assertEqual(baseline["approvedBy"], "Jane Engineer")
        self.assertEqual(
            baseline["approvalAttestation"]["identityAuthentication"], "not_performed"
        )
        state = json.loads(
            (self.tmp / "docs/engineering/project-state.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(state["architectureBaselineVersion"], "1.0.0")
        self.assertEqual(state["lifecycle"]["phase"], "ARCHITECTURE_APPROVED")
        approvals = (self.tmp / "docs/engineering/approvals.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(approvals.count("BASELINE-APPROVAL-1.0.0"), 1)
        self.assertFalse((self.tmp / "docs/engineering/approval-journal.json").exists())

    def test_repeat_approval_is_idempotent(self) -> None:
        _install_completed_review(self.tmp)
        first, _out, err = self._approve("--attest", ATTEST)
        self.assertEqual(first, 0, err)
        second, out, err = self._approve("--attest", ATTEST)
        self.assertEqual(second, 0, err)
        self.assertIn("already approved", out)
        approvals = (self.tmp / "docs/engineering/approvals.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(approvals.count("BASELINE-APPROVAL-1.0.0"), 1)

    def test_missing_attestation_does_not_approve(self) -> None:
        _install_completed_review(self.tmp)
        code, _out, err = self._approve()
        self.assertEqual(code, 1)
        self.assertIn("APPROVE BASELINE 1.0.0", err)
        baseline = json.loads((self.tmp / BASELINE_REL).read_text(encoding="utf-8"))
        self.assertEqual(baseline["status"], "draft")

    def test_yes_flag_is_not_a_bypass(self) -> None:
        with self.assertRaises(SystemExit) as caught, redirect_stderr(io.StringIO()):
            main(
                [
                    "approve-baseline",
                    "--project",
                    str(self.tmp),
                    "--approver",
                    "Jane Engineer",
                    "--yes",
                ]
            )
        self.assertEqual(caught.exception.code, 2)


class WorkflowFixtureTests(unittest.TestCase):
    """WF-03: production LLD validator on conflict fixture."""

    def test_wf03_lld_conflict_via_validate_lld(self) -> None:
        fx = REPO / "evals/workflow-evals/fixtures/hld-lld-conflict"
        errs = validate_lld(fx)
        self.assertTrue(
            any("ownership conflict" in e and "FeedItem" in e for e in errs),
            errs,
        )

    def test_experience_index_valid(self) -> None:
        errs = validate_experience_index(REPO)
        self.assertEqual(errs, [], errs)


class AcceptedAdrPersistenceTests(unittest.TestCase):
    def test_accepted_decision_not_invalidated_by_scaffold(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="eng-dec-"))
        _copy_engineering_scaffold(tmp)
        dec = json.loads((tmp / "docs/engineering/decisions.json").read_text())
        dec["decisions"] = [
            {
                "decisionId": "DEC-MSG-001",
                "authority": "HUMAN_APPROVAL_REQUIRED",
                "status": "accepted",
            }
        ]
        (tmp / "docs/engineering/decisions.json").write_text(json.dumps(dec))
        errs = validate_all(tmp, None)
        self.assertFalse(any("unknown" in e and "DEC-MSG-001" in e for e in errs))
        shutil.rmtree(tmp, ignore_errors=True)


class LifecycleTransitionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="eng-life-"))
        _copy_engineering_scaffold(self.tmp)
        _ready_baseline(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _transition(self, phase: str, *extra: str) -> tuple[int, str, str]:
        return _cli(["transition", "--project", str(self.tmp), "--to", phase, *extra])

    def test_arbitrary_forward_jump_rejected(self) -> None:
        code, _out, err = self._transition("PRODUCTION_READINESS", "--force")
        self.assertEqual(code, 1)
        self.assertIn("cannot skip", err)
        self.assertIn("mandatory", err)
        state = json.loads(
            (self.tmp / "docs/engineering/project-state.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(state["lifecycle"]["phase"], "DISCOVERY")

    def test_force_does_not_bypass_mandatory_phases(self) -> None:
        _set_phase(self.tmp, "ARCHITECTURE_DRAFT")
        code, _out, err = self._transition(
            "IMPLEMENTATION", "--force", "--skip-reason", "ship it"
        )
        self.assertEqual(code, 1)
        self.assertIn("INTERNAL_REVIEW", err)
        self.assertIn("ARCHITECTURE_APPROVED", err)
        state = json.loads(
            (self.tmp / "docs/engineering/project-state.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(state["lifecycle"]["phase"], "ARCHITECTURE_DRAFT")

    def test_optional_skip_requires_reason_and_is_recorded(self) -> None:
        _install_completed_review(self.tmp)
        code, _out, err = _cli(
            [
                "approve-baseline",
                "--project",
                str(self.tmp),
                "--approver",
                "Jane Engineer",
                "--attest",
                ATTEST,
            ]
        )
        self.assertEqual(code, 0, err)
        refused, _out, err = self._transition("IMPLEMENTATION", "--force")
        self.assertEqual(refused, 1)
        self.assertIn("--skip-reason", err)
        reason = "No high-risk component needs an LLD before the first slice."
        ok, out, err = self._transition(
            "IMPLEMENTATION", "--force", "--skip-reason", reason
        )
        self.assertEqual(ok, 0, err)
        self.assertIn("ARCHITECTURE_APPROVED -> IMPLEMENTATION", out)
        state = json.loads(
            (self.tmp / "docs/engineering/project-state.json").read_text(
                encoding="utf-8"
            )
        )
        skipped = state["lifecycle"]["skippedPhases"]
        self.assertEqual(skipped[-1]["phase"], "COMPONENT_DESIGN")
        self.assertEqual(skipped[-1]["reason"], reason)
        self.assertIn(
            "transition:ARCHITECTURE_APPROVED->IMPLEMENTATION",
            state["lastCompletedOperation"]["operation"],
        )
        self.assertIn("COMPONENT_DESIGN", state["lastCompletedOperation"]["notes"])

    def test_optional_skip_blocked_when_component_design_is_required(self) -> None:
        _install_completed_review(self.tmp)
        code, _out, err = _cli(
            [
                "approve-baseline",
                "--project",
                str(self.tmp),
                "--approver",
                "Jane Engineer",
                "--attest",
                ATTEST,
            ]
        )
        self.assertEqual(code, 0, err)
        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["componentDesignRequired"] = True
        _write_json(state_path, state)
        refused, _out, err = self._transition(
            "IMPLEMENTATION",
            "--force",
            "--skip-reason",
            "try to skip required design",
        )
        self.assertEqual(refused, 1)
        self.assertIn("COMPONENT_DESIGN", err)

    def test_human_decision_phase_skips_only_when_nothing_is_outstanding(self) -> None:
        _install_completed_review(self.tmp)
        code, _out, err = _cli(
            [
                "approve-baseline",
                "--project",
                str(self.tmp),
                "--approver",
                "Jane Engineer",
                "--attest",
                ATTEST,
            ]
        )
        self.assertEqual(code, 0, err)
        _set_phase(self.tmp, "INTERNAL_REVIEW")
        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["outstandingHumanDecisions"] = ["DEC-9"]
        _write_json(state_path, state)
        blocked, _out, err = self._transition(
            "ARCHITECTURE_APPROVED",
            "--force",
            "--skip-reason",
            "no meeting needed",
        )
        self.assertEqual(blocked, 1)
        self.assertIn("HUMAN_DECISION_REQUIRED", err)

        state["outstandingHumanDecisions"] = []
        _write_json(state_path, state)
        ok, _out, err = self._transition(
            "ARCHITECTURE_APPROVED",
            "--force",
            "--skip-reason",
            "no outstanding human decisions",
        )
        self.assertEqual(ok, 0, err)
        saved = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(
            saved["lifecycle"]["skippedPhases"][-1]["phase"], "HUMAN_DECISION_REQUIRED"
        )

    def test_verification_evidence_required_before_production_readiness(self) -> None:
        _install_completed_review(self.tmp)
        code, _out, err = _cli(
            [
                "approve-baseline",
                "--project",
                str(self.tmp),
                "--approver",
                "Jane Engineer",
                "--attest",
                ATTEST,
            ]
        )
        self.assertEqual(code, 0, err)
        _set_phase(self.tmp, "VERIFICATION")
        blocked, _out, err = self._transition("PRODUCTION_READINESS")
        self.assertEqual(blocked, 1)
        self.assertIn("not a pass", err)

        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        log = self.tmp / ".verification" / "full.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("verification failed: 1 test failed\n", encoding="utf-8")
        state["verificationEvidence"] = {
            "status": "fail",
            "command": "scripts/verify.sh full",
            "logPath": ".verification/full.log",
        }
        _write_json(state_path, state)
        failed, _out, err = self._transition("PRODUCTION_READINESS")
        self.assertEqual(failed, 1)
        self.assertIn("not a pass", err)

        log.write_text("verification passed\n", encoding="utf-8")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["verificationEvidence"]["status"] = "pass"
        _write_json(state_path, state)
        ok, _out, err = self._transition("PRODUCTION_READINESS")
        self.assertEqual(ok, 0, err)

    def test_completion_requires_readiness_or_exemption(self) -> None:
        _set_phase(self.tmp, "PRODUCTION_READINESS")
        blocked, _out, err = self._transition("COMPLETE")
        self.assertEqual(blocked, 1)
        self.assertIn("readinessCriteriaMet", err)

        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["readinessCriteriaMet"] = True
        _write_json(state_path, state)
        missing_log, _out, err = self._transition("COMPLETE")
        self.assertEqual(missing_log, 1)
        self.assertIn("not a pass", err)
        state["readinessCriteriaMet"] = False
        _write_json(state_path, state)

        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["completionExemption"] = {
            "authorizedBy": "claude",
            "reason": "An assistant cannot authorize completion.",
        }
        _write_json(state_path, state)
        ai, _out, err = self._transition("COMPLETE")
        self.assertEqual(ai, 1)

        state["completionExemption"] = {
            "authorizedBy": "Jane Engineer",
            "reason": "Prototype was retired before launch.",
        }
        _write_json(state_path, state)
        ok, _out, err = self._transition("COMPLETE")
        self.assertEqual(ok, 0, err)
        saved = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["lifecycle"]["phase"], "COMPLETE")
        self.assertEqual(saved["lifecycle"]["status"], "complete")

    def test_adjacent_and_requirements_gate_still_work(self) -> None:
        err = validate_phase_transition(
            self.tmp, "DISCOVERY", "REQUIREMENTS_DRAFT", force=False
        )
        self.assertIsNone(err)
        code, _out, trans_err = self._transition("REQUIREMENTS_DRAFT")
        self.assertEqual(code, 0, trans_err)
        blocked, _out, err_text = self._transition("ARCHITECTURE_DRAFT")
        self.assertEqual(blocked, 1)
        self.assertIn("requirements", err_text)
        state_path = self.tmp / "docs/engineering/project-state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["requirementsVersion"] = "0.1.0"
        _write_json(state_path, state)
        ok, _out, err_text = self._transition("ARCHITECTURE_DRAFT")
        self.assertEqual(ok, 0, err_text)


class ComprehensiveLldValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="eng-lld-all-"))
        _copy_engineering_scaffold(self.tmp)
        _ready_baseline(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _validate_all(self) -> tuple[int, str, str]:
        return _cli(["validate", "--project", str(self.tmp), "--target", "all"])

    def test_early_project_without_lld_passes(self) -> None:
        code, out, err = self._validate_all()
        self.assertEqual(code, 0, out + err)
        self.assertIn("PASSED", out)

    def test_target_all_rejects_bad_lld_metadata(self) -> None:
        arch = self.tmp / "docs/architecture"
        (arch / "lld-owner.md").write_text(
            '---\n{"componentId":"post-service","baselineVersion":"1.0.0","ownsEntities":["FeedItem"]}\n---\n',
            encoding="utf-8",
        )
        code, out, _err = self._validate_all()
        self.assertEqual(code, 1)
        self.assertIn("ownership conflict", out)

        (arch / "lld-owner.md").unlink()
        (arch / "lld-unknown.md").write_text(
            '---\n{"componentId":"missing-service","baselineVersion":"1.0.0","ownsEntities":[]}\n---\n',
            encoding="utf-8",
        )
        code, out, _err = self._validate_all()
        self.assertEqual(code, 1)
        self.assertIn("unknown componentId", out)

        (arch / "lld-unknown.md").unlink()
        (arch / "lld-version.md").write_text(
            '---\n{"componentId":"timeline-service","baselineVersion":"9.9.9","ownsEntities":["FeedItem"]}\n---\n',
            encoding="utf-8",
        )
        code, out, _err = self._validate_all()
        self.assertEqual(code, 1)
        self.assertIn("baselineVersion", out)

        (arch / "lld-version.md").unlink()
        (arch / "lld-bad.md").write_text("---\nnot-json\n---\n", encoding="utf-8")
        code, out, _err = self._validate_all()
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", out)

    def test_nested_lld_path_is_discovered(self) -> None:
        nested = self.tmp / "docs/architecture/lld"
        nested.mkdir(parents=True)
        (nested / "lld-timeline.md").write_text(
            '---\n{"componentId":"timeline-service","baselineVersion":"1.0.0","ownsEntities":["FeedItem"]}\n---\n\n# LLD\n',
            encoding="utf-8",
        )
        code, out, err = self._validate_all()
        self.assertEqual(code, 0, out + err)


class ImpactCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="eng-impact-"))
        _copy_engineering_scaffold(self.tmp)
        self.report = self.tmp / "docs/engineering/change-impact.md"
        self.report.write_bytes(b"# Change impact log\n\n## Entries\n\n_None yet._\n")
        self.before = self.report.read_bytes()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_registry(self, artifacts: list[dict]) -> None:
        _write_json(
            self.tmp / "docs/engineering/artifact-dependencies.json",
            {"schemaVersion": 1, "artifacts": artifacts},
        )

    def _chain(self) -> None:
        self._write_registry(
            [
                {
                    "artifactId": "PRD",
                    "path": "docs/product/PRD.md",
                    "version": "2.0.0",
                    "status": "approved",
                    "dependencies": [],
                    "upstreamVersions": {},
                },
                {
                    "artifactId": "HLD",
                    "path": "docs/architecture/hld.md",
                    "version": "1.0.0",
                    "status": "approved",
                    "dependencies": ["PRD"],
                    "upstreamVersions": {"PRD": "1.0.0"},
                },
                {
                    "artifactId": "LLD-FEED",
                    "path": "docs/architecture/lld-feed.md",
                    "version": "1.0.0",
                    "status": "approved",
                    "dependencies": ["HLD"],
                    "upstreamVersions": {"HLD": "1.0.0"},
                },
                {
                    "artifactId": "API",
                    "path": "docs/api/openapi.yaml",
                    "version": "1.0.0",
                    "status": "draft",
                    "dependencies": ["LLD-FEED"],
                    "upstreamVersions": {"LLD-FEED": "1.0.0"},
                },
            ]
        )

    def _impact(self, *extra: str) -> tuple[int, str, str]:
        return _cli(["impact", "--project", str(self.tmp), *extra])

    def test_linear_and_transitive_chain_via_cli(self) -> None:
        self._chain()
        code, out, _err = self._impact("--artifact", "HLD", "--upstream", "PRD")
        self.assertEqual(code, 0, out)
        payload = json.loads(out)
        self.assertEqual(payload["graphErrors"], [])
        by_id = {row["artifactId"]: row for row in payload["report"]}
        self.assertEqual(by_id["HLD"]["classification"], "REQUIRES_UPDATE")
        self.assertEqual(by_id["LLD-FEED"]["classification"], "NEEDS_REVIEW")
        self.assertEqual(by_id["API"]["classification"], "NEEDS_REVIEW")
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("REQUIRES_UPDATE", text)
        self.assertIn("LLD-FEED", text)

    def test_dry_run_does_not_modify_report(self) -> None:
        self._chain()
        code, _out, err = self._impact(
            "--artifact", "HLD", "--upstream", "PRD", "--dry-run"
        )
        self.assertEqual(code, 0, err)
        self.assertIn("dry-run", err)
        self.assertEqual(self.report.read_bytes(), self.before)

    def test_invalid_graphs_return_nonzero_and_do_not_write(self) -> None:
        self._chain()
        cases = [
            (["--artifact", "NOPE"], "unknown artifact"),
            (["--artifact", "PRD", "--upstream", "NOPE"], "unknown upstream"),
        ]
        for args, needle in cases:
            code, out, _err = self._impact(*args)
            self.assertEqual(code, 1, out)
            self.assertIn(needle, out)
            self.assertEqual(self.report.read_bytes(), self.before)

        self._write_registry(
            [
                {
                    "artifactId": "A",
                    "path": "a",
                    "version": "1.0.0",
                    "status": "draft",
                    "dependencies": ["B"],
                    "upstreamVersions": {},
                },
                {
                    "artifactId": "B",
                    "path": "b",
                    "version": "1.0.0",
                    "status": "draft",
                    "dependencies": ["A"],
                    "upstreamVersions": {},
                },
            ]
        )
        code, out, _err = self._impact("--artifact", "A")
        self.assertEqual(code, 1, out)
        self.assertIn("cycle", out)
        self.assertEqual(self.report.read_bytes(), self.before)

        self._write_registry(
            [
                {
                    "artifactId": "PRD",
                    "path": "docs/product/PRD.md",
                    "version": "1.0.0",
                    "status": "draft",
                    "dependencies": ["MISSING"],
                    "upstreamVersions": {},
                }
            ]
        )
        code, out, _err = self._impact("--artifact", "PRD")
        self.assertEqual(code, 1, out)
        self.assertIn("MISSING", out)
        self.assertEqual(self.report.read_bytes(), self.before)


class ApprovalRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="eng-recover-"))
        _copy_engineering_scaffold(self.tmp)
        _ready_baseline(self.tmp)
        _install_completed_review(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _retry(self) -> tuple[bool, str, bool]:
        return approve_baseline(self.tmp, approver="Jane Engineer", attest=ATTEST)

    def test_interrupt_then_retry_completes_once(self) -> None:
        for stage in ("journal", "baseline", "state", "approvals"):
            with self.subTest(stage=stage):
                shutil.rmtree(self.tmp, ignore_errors=True)
                self.tmp = Path(tempfile.mkdtemp(prefix="eng-recover-"))
                _copy_engineering_scaffold(self.tmp)
                _ready_baseline(self.tmp)
                _install_completed_review(self.tmp)
                ok, msg, _dup = approve_baseline(
                    self.tmp,
                    approver="Jane Engineer",
                    attest=ATTEST,
                    _interrupt_after=stage,
                )
                self.assertFalse(ok, msg)
                self.assertIn("interrupted", msg)
                self.assertTrue(
                    (self.tmp / "docs/engineering/approval-journal.json").exists()
                )
                ok, msg, dup = self._retry()
                self.assertTrue(ok, msg)
                self.assertFalse(dup)
                approvals = (self.tmp / "docs/engineering/approvals.md").read_text(
                    encoding="utf-8"
                )
                self.assertEqual(approvals.count("BASELINE-APPROVAL-1.0.0"), 1)
                state = json.loads(
                    (self.tmp / "docs/engineering/project-state.json").read_text(
                        encoding="utf-8"
                    )
                )
                baseline = json.loads(
                    (self.tmp / BASELINE_REL).read_text(encoding="utf-8")
                )
                self.assertEqual(baseline["status"], "approved")
                self.assertEqual(
                    state["architectureBaselineVersion"], baseline["version"]
                )
                self.assertFalse(
                    (self.tmp / "docs/engineering/approval-journal.json").exists()
                )
                again, _msg, dup = self._retry()
                self.assertTrue(again)
                self.assertTrue(dup)
                approvals = (self.tmp / "docs/engineering/approvals.md").read_text(
                    encoding="utf-8"
                )
                self.assertEqual(approvals.count("BASELINE-APPROVAL-1.0.0"), 1)

    def test_malformed_journal_is_unrecoverable(self) -> None:
        (self.tmp / "docs/engineering/approval-journal.json").write_text(
            "{", encoding="utf-8"
        )
        ok, msg, _dup = self._retry()
        self.assertFalse(ok)
        self.assertIn("malformed", msg)
        self.assertIn("unrecoverable", msg)

    def test_divergent_baseline_is_unrecoverable(self) -> None:
        ok, msg, _dup = approve_baseline(
            self.tmp,
            approver="Jane Engineer",
            attest=ATTEST,
            _interrupt_after="journal",
        )
        self.assertFalse(ok, msg)
        baseline_path = self.tmp / BASELINE_REL
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        baseline["version"] = "9.9.9"
        _write_json(baseline_path, baseline)
        ok, msg, _dup = self._retry()
        self.assertFalse(ok)
        self.assertIn("unrecoverable", msg)
        state = json.loads(
            (self.tmp / "docs/engineering/project-state.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertIsNone(state["architectureBaselineVersion"])


if __name__ == "__main__":
    unittest.main()
