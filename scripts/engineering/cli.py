#!/usr/bin/env python3
"""Engineering state validation, lifecycle transitions, and change-impact analysis.

Standard library only.

  validate    --project DIR [--target all|state|decisions|artifacts|baseline|findings]
  transition  --project DIR --to PHASE [--force]
  impact      --project DIR --artifact ARTIFACT_ID [--upstream ARTIFACT_ID]
  experience  --tags tag1,tag2   # requires --template on parent parser

Global flag `--template` must appear **before** the subcommand, e.g.
`cli.py --template $AI_ENGINEERING_TEMPLATE validate --project .`
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engineering_lib import (
    PHASE_ORDER,
    VALID_TRANSITIONS,
    analyze_impact,
    load_json,
    search_experience,
    validate_all,
    validate_baseline,
    validate_phase_transition,
)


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
        sys.exit(1)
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
        from engineering_lib import validate_artifacts

        errors.extend(validate_artifacts(root))
    if target == "decisions":
        from engineering_lib import validate_decisions_assumptions

        errors.extend(validate_decisions_assumptions(root))
    if target == "findings":
        from engineering_lib import validate_findings

        errors.extend(validate_findings(root))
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
    err = validate_phase_transition(current, target, force=args.force)
    if err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    state["lifecycle"]["phase"] = target
    if target == "COMPLETE":
        state["lifecycle"]["status"] = "complete"
    else:
        state["lifecycle"]["status"] = "in_progress"
    state["lastCompletedOperation"] = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "operation": f"transition:{current}->{target}",
        "notes": args.notes or "",
    }
    state_path.write_text(json.dumps(state, indent=2) + "\n")
    print(f"transition OK: {current} -> {target}")
    return 0


def cmd_impact(args: argparse.Namespace) -> int:
    root = _project_root(args.project)
    report = analyze_impact(root, args.artifact, upstream_id=args.upstream)
    out = root / "docs" / "engineering" / "change-impact.md"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    block = f"\n## {stamp} — impact on `{args.artifact}`\n\n"
    if args.upstream:
        block += f"Upstream change: `{args.upstream}`\n\n"
    for row in report:
        block += f"- **{row['artifactId']}** ({row['path']}): `{row['classification']}` — {row['reason']}\n"
    if out.exists():
        text = out.read_text()
        if "## Entries" in text:
            text = text.replace("##_ENTRIES_ANCHOR_##", "")  # legacy
            parts = text.split("## Entries", 1)
            text = (
                parts[0] + "## Entries" + block + (parts[1] if len(parts) > 1 else "")
            )
        else:
            text += block
    else:
        text = "# Change impact log\n" + block
    out.write_text(text)
    print(json.dumps(report, indent=2))
    return 0


def cmd_experience(args: argparse.Namespace) -> int:
    template = _template_root(args.template)
    if template is None:
        print(
            "error: set AI_ENGINEERING_TEMPLATE or pass --template to the ai-engineering-template repo",
            file=sys.stderr,
        )
        return 1
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    hits = search_experience(template, tags=tags, query=args.query)
    print(json.dumps(hits, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--template", help="template repo (defaults to parent of scripts/engineering)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("validate")
    p.add_argument("--project", required=True)
    p.add_argument(
        "--target",
        default="all",
        choices=("all", "state", "decisions", "artifacts", "baseline", "findings"),
    )

    p = sub.add_parser("transition")
    p.add_argument("--project", required=True)
    p.add_argument("--to", required=True, choices=PHASE_ORDER)
    p.add_argument(
        "--force", action="store_true", help="allow non-adjacent skip transitions"
    )
    p.add_argument("--notes", default="")

    p = sub.add_parser("impact")
    p.add_argument("--project", required=True)
    p.add_argument("--artifact", required=True)
    p.add_argument("--upstream", default=None)

    p = sub.add_parser("experience")
    p.add_argument("--tags", default="")
    p.add_argument("--query", default="")

    args = ap.parse_args(argv)
    return {
        "validate": cmd_validate,
        "transition": cmd_transition,
        "impact": cmd_impact,
        "experience": cmd_experience,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
