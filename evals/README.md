# Evaluation framework

Measures Claude's actual engineering capability with this environment, so improvements to skills,
agents and rules can be compared over time. Scenarios are version-controlled; results are recorded
per run in `evals/results/`.

> **Status honesty:** A scenario being listed here does **not** mean any such system has been built
> or validated. Architecture evals grade *design documents*. Only implementation evals with passing
> automated tests count as evidence that code works.

## Suites
| Suite | Graded artifact | How |
|---|---|---|
| `architecture-evals/` | PRD digest, capacity estimates, HLD, LLD, diagrams, ADRs, failure analysis | Rubric (`rubric.md`), 10 dimensions × 0–4, weighted |
| `implementation-evals/` | Working code + tests in a scratch project | Hidden/provided acceptance tests must pass; rubric for quality |
| `security-evals/` | Review findings on seeded-vulnerability scenarios | Recall/precision against the answer key |
| `workflow-evals/` | Orchestration, state, assumptions, impact, escalation | Rubric per scenario + `scripts/engineering/tests/test_engineering.py` |

## Running an architecture eval
1. Create a scratch project: `/new-project` (or copy a fresh template) — never inside this repo.
2. Start a **fresh** Claude session there and paste only the scenario's *Problem statement* and
   *Requirements* sections (not the evaluation criteria — that would leak the answer key).
3. Ask: "Run /system-architecture for this problem and produce the deliverables listed."
4. Grade with `architecture-evals/rubric.md`. Prefer a different human or a fresh Claude session
   with the `architecture-reviewer` agent as grader; record both if available.
5. Record results with `results/RESULT_TEMPLATE.md` as `results/YYYY-MM-DD-<scenario>-<model>.md`.

## Comparing runs
Keep the scenario text fixed between runs (bump its `version` when changing it). Record the template
version (`TEMPLATE_VERSION`), model, plugins enabled and skills version so regressions can be traced.
