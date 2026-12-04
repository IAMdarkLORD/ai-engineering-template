# Equivalent practices for other backend stacks

Use when the project is not Java/Spring. Same principles; different tools.

| Concern | Node.js / TypeScript | Python | Go |
|---|---|---|---|
| Framework | NestJS (structure) or Fastify (lean) | FastAPI / Django | net/http + chi, or gRPC |
| Validation | zod / class-validator | Pydantic v2 | go-playground/validator |
| DB access | Prisma / Drizzle / Kysely | SQLAlchemy 2.x | sqlc / pgx |
| Migrations | Prisma Migrate / node-pg-migrate | Alembic / Django migrations | goose / atlas |
| Unit tests | Vitest / node:test | pytest | testing + testify |
| Integration | Testcontainers for Node | testcontainers-python | testcontainers-go |
| Lint/format | ESLint + Prettier, `tsc --noEmit` | Ruff (lint+format), mypy/pyright | gofmt, go vet, staticcheck |
| Observability | @opentelemetry/sdk-node, prom-client | opentelemetry-python, prometheus-client | otel-go, client_golang |
| Concurrency notes | single event loop — never block it; offload CPU work to workers | async for I/O, processes for CPU (GIL) | goroutines + context cancellation; bound with semaphores |

Pick the alternative stack only when it fits better (team skills, ecosystem, latency/cost profile,
existing codebase) and record the reason in an ADR.
