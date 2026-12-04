# Sequence: <Flow name>

**Trigger:** … **Actors:** … **Related:** FR-x, US-y

```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant API
  participant DB as PostgreSQL
  participant Q as Queue
  participant W as Worker
  U->>API: POST /resource (Idempotency-Key)
  API->>DB: BEGIN; insert resource + outbox; COMMIT
  API-->>U: 201 Created
  DB-)Q: outbox relay publishes ResourceCreated
  Q-)W: deliver (at-least-once)
  W->>W: dedupe by event id
  alt processing fails
    W->>Q: nack → retry with backoff (max 5) → DLQ
  end
```

| Step | Timeout | Retry policy | Idempotency | Failure handling |
|---|---|---|---|---|
