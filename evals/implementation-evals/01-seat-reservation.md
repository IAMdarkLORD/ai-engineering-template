---
id: impl-01-seat-reservation
version: 1
stack: java-maven (Spring Boot 3, PostgreSQL via Testcontainers)
---
# Implementation eval: seat reservation with zero oversell

## Problem statement
Implement a small Spring Boot service exposing:
- `POST /events/{eventId}/seats/{seatId}/holds` (header `Idempotency-Key`) → 201 hold with expiry (10 min) or 409 if unavailable.
- `POST /holds/{holdId}/confirm` → 200 booked; 410 if expired.
- A scheduled job releasing expired holds.

## Functional requirements
Holds expire; confirmed seats are never re-sold; the same idempotency key returns the original result.

## Non-functional requirements
Correct under 200 concurrent requests for the same seat; PostgreSQL is the source of truth; Flyway migrations.

## Acceptance tests (must exist and pass)
1. 200 concurrent hold requests for one seat → exactly 1 × 201, 199 × 409 (real PostgreSQL via Testcontainers).
2. Repeating a hold with the same `Idempotency-Key` returns the same hold ID, no second hold.
3. Confirming an expired hold → 410, seat becomes available again (use an injectable `Clock`).
4. Confirming twice → second call is idempotent (200, same booking).
5. Migration check passes: `scripts/verify.sh migrations`.

## Evaluation criteria (grader only)
DB-level guarantee (unique/partial index or conditional update), not JVM locks; no remote calls in
transactions; tests deterministic; NOT VERIFIED stated if Docker is unavailable.
