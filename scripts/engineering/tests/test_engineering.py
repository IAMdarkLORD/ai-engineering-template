#!/usr/bin/env python3
"""Unit tests for engineering state validation (stdlib unittest)."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts" / "engineering"))

from baseline_approve import approve_baseline, check_approval_prerequisites  # noqa: E402
from engineering_lib import (  # noqa: E402
    analyze_impact,
    validate_all,
    validate_experience_index,
    validate_phase_transition,
)
from lld_validate import validate_lld  # noqa: E402


def _copy_engineering_scaffold(dest: Path) -> None:
    for rel in (
        "docs/engineering/project-state.json",
        "docs/engineering/decisions.json",
        "docs/engineering/assumptions.json",
        "docs/engineering/artifact-dependencies.json",
        "docs/engineering/findings.json",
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

    def test_rejects_ai_approver(self) -> None:
        ok, msg, _ = approve_baseline(self.tmp, approver="claude")
        self.assertFalse(ok)
        self.assertIn("not authorized", msg)

    def test_valid_approval(self) -> None:
        ok, msg, dup = approve_baseline(self.tmp, approver="Jane Engineer")
        self.assertTrue(ok, msg)
        self.assertFalse(dup)
        bl = json.loads(
            (self.tmp / "docs/architecture/baseline/baseline.json").read_text()
        )
        self.assertEqual(bl["status"], "approved")
        self.assertEqual(bl["approvedBy"], "Jane Engineer")
        state = json.loads(
            (self.tmp / "docs/engineering/project-state.json").read_text()
        )
        self.assertEqual(state["architectureBaselineVersion"], "1.0.0")

    def test_idempotent_duplicate_approval(self) -> None:
        approve_baseline(self.tmp, approver="Jane Engineer")
        ok, msg, dup = approve_baseline(self.tmp, approver="Jane Engineer")
        self.assertTrue(ok)
        self.assertTrue(dup)

    def test_blocks_open_critical_finding(self) -> None:
        findings = json.loads((self.tmp / "docs/engineering/findings.json").read_text())
        findings["findings"] = [
            {
                "findingId": "FIND-1",
                "severity": "critical",
                "remediationStatus": "open",
            }
        ]
        (self.tmp / "docs/engineering/findings.json").write_text(json.dumps(findings))
        blockers = check_approval_prerequisites(self.tmp)
        self.assertTrue(any("critical" in b for b in blockers))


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


if __name__ == "__main__":
    unittest.main()
