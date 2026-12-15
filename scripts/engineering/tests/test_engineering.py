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

from engineering_lib import (  # noqa: E402
    analyze_impact,
    validate_all,
    validate_phase_transition,
)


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

    def test_transition_rules(self) -> None:
        self.assertIsNone(
            validate_phase_transition("DISCOVERY", "REQUIREMENTS_DRAFT", force=False)
        )
        self.assertIsNotNone(
            validate_phase_transition("DISCOVERY", "COMPLETE", force=False)
        )
        self.assertIsNone(
            validate_phase_transition("DISCOVERY", "COMPLETE", force=True)
        )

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
        self.assertTrue(any("broken dependency" in e for e in errs))

    def test_impact_detects_downstream(self) -> None:
        reg_path = self.tmp / "docs/engineering/artifact-dependencies.json"
        reg = json.loads(reg_path.read_text())
        reg["artifacts"] = [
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
        ]
        reg_path.write_text(json.dumps(reg))
        report = analyze_impact(self.tmp, "HLD", upstream_id="PRD")
        self.assertTrue(
            any(
                r["artifactId"] == "HLD" and r["classification"] == "REQUIRES_UPDATE"
                for r in report
            )
        )


class WorkflowFixtureTests(unittest.TestCase):
    """Structural tests for eval fixtures under evals/workflow-evals/fixtures/."""

    def test_hld_lld_conflict_fixture(self) -> None:
        fx = REPO / "evals/workflow-evals/fixtures/hld-lld-conflict"
        if not fx.exists():
            self.skipTest("fixture not present")
        baseline = json.loads(
            (fx / "docs/architecture/baseline/baseline.json").read_text()
        )
        owners = {
            d["entity"]: d["ownerComponentId"]
            for d in baseline.get("dataOwnership", [])
        }
        lld_text = (fx / "docs/architecture/lld-feed.md").read_text()
        self.assertIn("feed-service", lld_text)
        self.assertEqual(owners.get("FeedItem"), "timeline-service")
        self.assertNotEqual(owners.get("FeedItem"), "feed-service")


if __name__ == "__main__":
    unittest.main()
