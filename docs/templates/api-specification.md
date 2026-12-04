# API Specification: <API name> v<major>

Machine-readable source of truth: `api/openapi.yaml` (or `.proto`). This document explains intent.

## Conventions
- Base URL / versioning: `/api/v1`; breaking changes → new major version.
- Auth: OAuth 2.1 bearer JWT (issuer, audience); scopes/roles per operation.
- Errors: RFC 9457 `application/problem+json` with `type`, `title`, `status`, `detail`, `traceId`.
- Pagination: cursor-based (`?cursor=…&limit=…`, max limit 100); response `nextCursor`.
- Idempotency: `Idempotency-Key` header required for POSTs that create resources or move money.
- Rate limits: `429` with `Retry-After`; limits per client/user.
- Timestamps: RFC 3339 UTC. Money: integer minor units + ISO 4217 currency.

## Operations
### POST /api/v1/orders
| Item | Value |
|---|---|
| Purpose | |
| AuthZ | caller must own `accountId` |
| Idempotent | yes, via `Idempotency-Key` (24 h retention) |
| Request | `{ "items": [{ "sku": "…", "qty": 1 }] }` |
| Responses | 201 created · 400 validation · 401 · 403 · 409 conflict (stock) · 422 business rule · 429 |
| Latency target | p95 < 300 ms |

## Events published (if any)
| Event | Topic/queue | Key | Schema | Compatibility |
|---|---|---|---|---|

## Deprecation policy
Notice period, `Deprecation`/`Sunset` headers.
