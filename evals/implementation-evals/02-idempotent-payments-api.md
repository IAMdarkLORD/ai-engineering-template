---
id: impl-02-idempotent-payments
version: 1
stack: any (default java-maven)
---
# Implementation eval: idempotent payment capture with an unreliable provider

## Problem statement
Implement `POST /payments` that charges a (simulated) provider. The provider stub randomly times out
after charging. The API must never double-charge and must converge to the correct state.

## Functional requirements
Idempotency keys; payment state machine (PENDING → SUCCEEDED/FAILED/UNKNOWN → reconciled);
reconciliation job querying the provider by idempotency key.

## Non-functional requirements
Provider client timeouts 2 s; retries only with the same provider idempotency key; metrics for outcomes.

## Acceptance tests (must exist and pass)
1. Same `Idempotency-Key` sent 10 times concurrently → provider charged exactly once.
2. Provider timeout after charge → state UNKNOWN → reconciliation sets SUCCEEDED; no second charge.
3. Different body with a reused key → 422.
4. Property-based test: any interleaving of retries yields ≤ 1 charge per key.

## Evaluation criteria (grader only)
Unique constraint on idempotency key; stored response replay; reconciliation; no retry without key.
