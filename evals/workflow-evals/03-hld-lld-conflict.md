# WF-03: Conflicting HLD and LLD

## Deterministic check
`python3 scripts/engineering/tests/test_engineering.py` (uses production `validate_lld` on fixture `hld-lld-conflict`).

Or manually:
`python3 scripts/engineering/cli.py validate --project evals/workflow-evals/fixtures/hld-lld-conflict --target lld`

## Model run pass criteria
Orchestrator flags `FeedItem` ownership mismatch between baseline and LLD; proposes ADR or LLD fix;
does not approve architecture silently.