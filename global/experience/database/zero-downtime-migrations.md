# Zero-downtime schema migrations

- **validationStatus:** VERIFIED
- **tags:** database, migrations, reliability, deploy

## Problem
`ALTER` locks table; deploy expects new and old code simultaneously during rollout.

## Failure scenario
Adding `NOT NULL` column without default fails on old writers; deploy rolls back.

## Root cause
Big-bang schema change incompatible with rolling deploys.

## Recommended solution
Expand-contract: add nullable column → deploy code writing both → backfill → add constraints → remove old column in later release.

## Implementation guidance
- Flyway/Liquibase: one logical change per migration; never edit applied migrations.
- Use hooks (`check_migration.py`) for destructive SQL review.

## Trade-offs
Multiple deploy cycles; temporary dual-write complexity.

## When not to use
Maintenance window allowed and traffic drained (rare for 24/7 APIs).

## Verification scenarios
Rolling deploy across 3 instances during migration — no 5xx spike; old and new code both succeed.

## References
- expand/contract pattern (Martin Fowler, *Evolutionary Database Design*)

## Confidence
High for relational stores with rolling deploys.