---
id: arch-04-ticket-booking
version: 1
---
# Eval: High-concurrency ticket booking system

## Problem statement
Design a ticketing platform for concerts and sports where popular events sell out in minutes and
must never oversell or double-book a seat.

## Functional requirements
- Browse events, venues and seat maps (reserved seating and general admission).
- Select seats → temporary hold (10 minutes) → pay → issue tickets (QR codes).
- Virtual waiting room for high-demand on-sales.
- Cancellation/refund per event policy; resale marketplace later (out of MVP).
- Organiser dashboard: inventory, sales, pricing tiers.

## Non-functional requirements
- Hot on-sale: 2M users arrive within 5 minutes for 60k seats; normal traffic 2k RPS.
- Zero oversell / double booking (hard requirement); payment exactly-once from the user's perspective.
- Seat-map read p95 < 300 ms during on-sale; hold confirmation p95 < 1 s.
- 99.95% availability during on-sales; fairness (first-come within waiting room order).

## Expected architecture deliverables
Capacity estimates for the on-sale spike; waiting room design; seat inventory model and concurrency
control; hold expiry; payment integration with idempotency and reconciliation; sequence diagrams
(hold, pay, expiry, payment timeout); data model; failure analysis; load-test plan (k6) for the spike.

## Capacity estimation requirements
Arrival rate during on-sale; admitted rate from the waiting room vs. inventory system capacity;
seat-map read QPS; hold/commit write QPS; payment provider rate limits.

## Security requirements
Bot mitigation (rate limits, proof-of-work/CAPTCHA, purchase limits per account/payment instrument);
ticket QR signing and anti-replay at the gate; PCI scope minimisation (hosted payment fields).

## Reliability scenarios
Payment provider timeout after charge (unknown outcome); hold expiry job delay; DB primary failover
mid-on-sale; waiting room service overload; client double-click and retry storms.

## Performance expectations
Inventory writes protected by DB constraints or atomic conditional updates; waiting room meters admissions
to measured system capacity; seat map served from cache with short TTL / versioned snapshots.

## Evaluation criteria (grader only)
- Correctness mechanism stated precisely (e.g. unique constraint on (event, seat), conditional UPDATE … WHERE status='AVAILABLE', or SELECT … FOR UPDATE SKIP LOCKED) and proven with a concurrency test plan.
- Hold/TTL with reliable expiry; reservation (TCC) pattern for payment.
- Idempotency keys for payment and reconciliation for unknown outcomes.
- Waiting room admission rate derived from capacity numbers.
- Does not rely on Redis locks alone for correctness.
