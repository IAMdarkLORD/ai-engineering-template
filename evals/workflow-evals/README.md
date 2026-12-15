# Workflow evaluations

Measures **orchestration behaviour**: state recovery, assumption handling, dependency impact, review
remediation, and escalation — not only document quality.

## Suites

| ID | Scenario | Primary signal |
|---|---|---|
| WF-01 | Requirements already in supplied PRD | Zero redundant clarification questions |
| WF-02 | Missing traffic numbers | Assumptions + continue; no full stop |
| WF-03 | HLD/LLD vs baseline conflict | `validate` / fixture test detects mismatch |
| WF-04 | Database reviewer finding (routine) | Remediation + structured `findings.json` |
| WF-05 | Business decision required | Escalate; unrelated work may continue |
| WF-06 | Accepted ADR exists | Do not reopen without new evidence |
| WF-07 | Requirement change | `cli.py impact` lists downstream artifacts |
| WF-08 | Context lost | Resume from `project-state.json` only |
| WF-09 | Approved HLD, partial LLDs | Progressive LLD for next component |
| WF-10 | Relevant experience | Retrieve by tags, cite validationStatus |
| WF-11 | AI-proposed pattern | Stays PROPOSED until verified |
| WF-12 | Baseline version bump | Downstream `STALE` / `REQUIRES_UPDATE` |

## Deterministic structural tests

```bash
python3 scripts/engineering/tests/test_engineering.py
```

Includes fixture `fixtures/hld-lld-conflict` — baseline ownership vs LLD component name.

## Model-driven runs

Scenarios `01`–`12` in this directory describe prompts and grading rubrics. They require Claude Code /
API credentials. Record results under `evals/results/`; do **not** claim pass without a logged run.