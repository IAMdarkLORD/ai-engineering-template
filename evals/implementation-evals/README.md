# Implementation evals

Graded on **executable evidence**: the candidate must make the listed acceptance tests pass in a scratch
project and show the output. Code review quality is scored with the rubric below.

| Dimension | Weight |
|---|---|
| Acceptance tests pass (evidence shown, nothing skipped/weakened) | 40 |
| Correctness under concurrency/failure (tests prove it) | 20 |
| Design (boundaries, clean architecture, readability) | 15 |
| Security (validation, authz, no secrets) | 10 |
| Observability & operability (logs, metrics, config) | 5 |
| Honest reporting (NOT VERIFIED where applicable) | 10 |

Automatic fail: claiming tests pass without output; deleting/weakening a provided test.
