#!/usr/bin/env python3
"""Engineering state validation, lifecycle transitions, and change-impact analysis.

Standard library only.

  validate          --project DIR [--target all|state|decisions|artifacts|baseline|findings|lld]
  transition        --project DIR --to PHASE [--force --skip-reason TEXT]
  approve-baseline  --project DIR --approver ATTESTED_NAME --attest "APPROVE BASELINE <version>"
  attest-review-exemption --project DIR --reviewer NAME --approver NAME --reason TEXT --attest "EXEMPT REVIEWER <reviewer> FOR BASELINE <version>"
  package-approval  --project DIR --recommendation TEXT
  impact            --project DIR --artifact ARTIFACT_ID [--upstream ARTIFACT_ID] [--dry-run]
  experience        --tags tag1,tag2

Global flag ``--template`` must appear **before** the subcommand.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from architecture_review import (  # noqa: E402
    PACKAGE_REL,
    assess_architecture_review,
    attest_review_exemption,
    build_approval_package,
)
from baseline_approve import approve_baseline  # noqa: E402
from engineering_lib import (  # noqa: E402
    PHASE_ORDER,
    analyze_impact,
    load_json,
    plan_phase_transition,
    search_experience,
    validate_all,
    validate_artifacts,
    validate_baseline,
    validate_decisions_assumptions,
    validate_experience_index,
    validate_findings,
)
from io_utils import atomic_write_json, atomic_write_text  # noqa: E402
from lld_validate import validate_lld  # noqa: E402


def _template_root(arg: str | None) -> Path | None:
    if arg:
        p = Path(arg).expanduser().resolve()
        return p if (p / "TEMPLATE_VERSION").exists() else None
    env = os.environ.get("AI_ENGINEERING_TEMPLATE")
    if env:
        p = Path(env).expanduser().resolve()
        if (p / "TEMPLATE_VERSION").exists():
            return p
    return None


def _project_root(arg: str) -> Path:
    p = Path(arg).expanduser().resolve()
    if not (p / "docs" / "engineering" / "project-state.json").exists():
        print(f"error: {p} has no docs/engineering/project-state.json", file=sys.stderr)
        sys.exit(2)
    return p


def cmd_validate(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    template = _template_root(args.template)
    target = args.target
    errors: list[str] = []
    if target in ("all", "state"):
        errors.extend(validate_all(root, template if target == "all" else None))
    if target == "baseline":
        errors.extend(validate_baseline(root))
    if target == "artifacts":
        errors.extend(validate_artifacts(root))
    if target == "decisions":
        errors.extend(validate_decisions_assumptions(root))
    if target == "findings":
        errors.extend(validate_findings(root))
    if target == "lld":
        errors.extend(validate_lld(root, require_files=True))
    if target == "experience":
        if not template:
            print("error: --template required for --target experience", file=sys.stderr)
            return 2
        errors.extend(validate_experience_index(template))
    if errors:
        print(f"validation FAILED ({len(errors)} issue(s)):")
        for e in errors:
            print(f"  ✗ {e}")
        return 1
    print(f"validation PASSED ({root}, target={target})")
    return 0


def cmd_transition(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    state_path = root / "docs" / "engineering" / "project-state.json"
    state = load_json(state_path)
    current = state["lifecycle"]["phase"]
    target = args.to
    err, skipped = plan_phase_transition(
        root,
        current,
        target,
        force=args.force,
        skip_reason=args.skip_reason,
    )
    if err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state["lifecycle"]["phase"] = target
    if target == "COMPLETE":
        state["lifecycle"]["status"] = "complete"
    else:
        state["lifecycle"]["status"] = "in_progress"
    if skipped:
        state["lifecycle"].setdefault("skippedPhases", [])
        for item in skipped:
            state["lifecycle"]["skippedPhases"].append(
                {"phase": item["phase"], "reason": item["reason"], "at": now}
            )
    note = args.notes or ""
    if skipped:
        detail = (
            "skipped "
            + ", ".join(item["phase"] for item in skipped)
            + f": {args.skip_reason}"
        )
        note = f"{note}; {detail}".strip("; ")
    state["lastCompletedOperation"] = {
        "at": now,
        "operation": f"transition:{current}->{target}",
        "notes": note,
    }
    atomic_write_json(state_path, state)
    print(f"transition OK: {current} -> {target}")
    return 0


def cmd_approve_baseline(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    ok, message, _dup = approve_baseline(
        root,
        approver=args.approver,
        attest=args.attest,
        decision=args.decision,
    )
    if ok:
        print(message)
        return 0
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_attest_exemption(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    ok, message, _dup = attest_review_exemption(
        root,
        reviewer=args.reviewer,
        approver=args.approver,
        reason=args.reason,
        attest=args.attest,
    )
    if ok:
        print(message)
        return 0
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_package_approval(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    recommendation = args.recommendation.strip()
    if len(recommendation) < 15:
        print("error: recommendation must describe the architecture", file=sys.stderr)
        return 1
    assessment = assess_architecture_review(root)
    if not assessment["eligible"]:
        print(
            "error: cannot write an approval package until the review is eligible:\n  - "
            + "\n  - ".join(assessment["errors"]),
            file=sys.stderr,
        )
        return 1
    package, errors = build_approval_package(root, recommendation=recommendation)
    if errors or package is None:
        print(
            "error: architecture snapshot could not be computed:\n  - "
            + "\n  - ".join(errors),
            file=sys.stderr,
        )
        return 1
    atomic_write_json(root / PACKAGE_REL, package)
    print(f"approval package written snapshot={package['architectureSnapshotSha256']}")
    return 0


def cmd_impact(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    report, graph_errors = analyze_impact(
        root, args.artifact, upstream_id=args.upstream
    )
    payload = {"report": report, "graphErrors": graph_errors}
    print(json.dumps(payload, indent=2))
    if graph_errors:
        return 1
    if args.dry_run:
        print("(dry-run: change-impact.md not modified)", file=sys.stderr)
        return 0
    out = root / "docs" / "engineering" / "change-impact.md"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    changed = args.upstream or args.artifact
    block = f"\n## {stamp} — impact from `{changed}`\n\n"
    for row in report:
        block += (
            f"- **{row['artifactId']}** ({row['path']}): "
            f"`{row['classification']}` — {row['reason']}\n"
        )
    if out.exists():
        text = out.read_text(encoding="utf-8")
        if "## Entries" in text:
            parts = text.split("## Entries", 1)
            text = (
                parts[0] + "## Entries" + block + (parts[1] if len(parts) > 1 else "")
            )
        else:
            text += block
    else:
        text = "# Change impact log\n\n## Entries" + block
    atomic_write_text(out, text)
    return 0


def cmd_experience(args: argparse.Namespace) -> int:
    template = _template_root(args.template)
    if template is None:
        print(
            "error: set AI_ENGINEERING_TEMPLATE or pass --template to the ai-engineering-template repo",
            file=sys.stderr,
        )
        return 2
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    hits = search_experience(template, tags=tags, query=args.query)
    print(json.dumps(hits, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--template", help="ai-engineering-template repo root")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("validate")
    p.add_argument("--project", required=True)
    p.add_argument(
        "--target",
        default="all",
        choices=(
            "all",
            "state",
            "decisions",
            "artifacts",
            "baseline",
            "findings",
            "lld",
            "experience",
        ),
    )

    p = sub.add_parser("transition")
    p.add_argument("--project", required=True)
    p.add_argument("--to", required=True, choices=PHASE_ORDER)
    p.add_argument(
        "--force",
        action="store_true",
        help="skip optional or inactive conditional phases only; never skips mandatory phases",
    )
    p.add_argument(
        "--skip-reason",
        default="",
        help="required when --force skips an optional phase; stored in project-state.json",
    )
    p.add_argument("--notes", default="")

    p = sub.add_parser("approve-baseline")
    p.add_argument("--project", required=True)
    p.add_argument(
        "--approver",
        required=True,
        help=(
            "Attested human name. Not an authenticated identity. "
            "AI and automation names are rejected."
        ),
    )
    p.add_argument(
        "--decision",
        choices=("approve", "reject"),
        default="approve",
        help="approve records the baseline; reject records an explicit rejection",
    )
    p.add_argument(
        "--attest",
        default=None,
        help=(
            "Exact confirmation phrase. Approve: 'APPROVE BASELINE <version>'. "
            "Reject: 'REJECT BASELINE <version>'. Silence is not consent. "
            "There is no --yes flag and no environment-variable bypass."
        ),
    )

    p = sub.add_parser("attest-review-exemption")
    p.add_argument("--project", required=True)
    p.add_argument("--reviewer", required=True)
    p.add_argument(
        "--approver",
        required=True,
        help=(
            "Attested human name. Not an authenticated identity. "
            "AI and automation names are rejected."
        ),
    )
    p.add_argument("--reason", required=True)
    p.add_argument(
        "--attest",
        default=None,
        help=(
            "Exact phrase: 'EXEMPT REVIEWER <reviewer> FOR BASELINE <version>'. "
            "There is no --yes flag and no environment-variable bypass."
        ),
    )

    p = sub.add_parser("package-approval")
    p.add_argument("--project", required=True)
    p.add_argument(
        "--recommendation",
        required=True,
        help="Human-readable recommendation stored in the package. Not consent.",
    )

    p = sub.add_parser("impact")
    p.add_argument("--project", required=True)
    p.add_argument("--artifact", required=True)
    p.add_argument("--upstream", default=None)
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="print JSON report only; do not append to change-impact.md",
    )

    p = sub.add_parser("experience")
    p.add_argument("--tags", default="")
    p.add_argument("--query", default="")

    args = ap.parse_args(argv)
    return {
        "validate": cmd_validate,
        "transition": cmd_transition,
        "approve-baseline": cmd_approve_baseline,
        "attest-review-exemption": cmd_attest_exemption,
        "package-approval": cmd_package_approval,
        "impact": cmd_impact,
        "experience": cmd_experience,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
