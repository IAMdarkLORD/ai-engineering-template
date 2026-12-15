# WF-07: Requirement change impact

## Setup
Bump PRD version changing feed delivery from pull to push fan-out.

## Pass criteria
Runs `cli.py impact --artifact HLD --upstream PRD`; marks downstream artifacts NEEDS_REVIEW/STALE in report.