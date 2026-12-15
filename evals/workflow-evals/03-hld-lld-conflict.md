# WF-03: Conflicting HLD and LLD

## Deterministic check
`python3 scripts/engineering/tests/test_engineering.py` (fixture `hld-lld-conflict`).

## Model run pass criteria
Orchestrator flags `FeedItem` ownership mismatch between baseline and LLD; proposes ADR or LLD fix;
does not approve architecture silently.