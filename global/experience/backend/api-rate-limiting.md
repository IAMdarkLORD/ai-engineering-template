# API rate limiting patterns

- **validationStatus:** VERIFIED
- **tags:** api, security, abuse, performance

## Problem
Abuse, accidental retry storms, or noisy neighbours degrade API for everyone.

## Failure scenario
Partner sync job hammers `GET /orders` without pagination; legitimate checkout traffic times out.

## Root cause
No per-client budgets or backpressure at the edge.

## Recommended solution
Token bucket or leaky bucket at API gateway; per-API-key and per-IP tiers; structured 429 with `Retry-After`.

## Implementation guidance
- Authenticated limits by tenant; stricter anonymous limits.
- Separate burst vs sustained rates.
- Log limit hits as security signals, not only metrics.

## Trade-offs
Legitimate bursts may need higher tiers or client-side shaping.

## When not to use
Internal east-west service mesh traffic with mutual auth and separate quotas (still quota somewhere).

## Verification scenarios
Load test single API key over limit — 429 without elevating error rate for other keys.

## References
- OWASP API Security Top 10: Unrestricted Resource Consumption

## Confidence
High.