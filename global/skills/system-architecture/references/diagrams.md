# Diagram templates (Mermaid)

Mermaid renders on GitHub and in most IDEs. Keep element names identical to the prose.
Mermaid C4 support is still marked experimental; if it renders poorly, use a `flowchart` with
C4-style labels (shown below) — the C4 *levels* matter more than the notation.

## C4 Level 1 — System context
```mermaid
flowchart LR
  user["Person: Shopper<br/>[browses and buys]"]
  admin["Person: Ops admin"]
  sys["Software System: Shop Platform"]
  pay["External System: Payment provider"]
  mail["External System: Email service"]
  user -->|"Uses (HTTPS)"| sys
  admin -->|"Manages catalogue (HTTPS)"| sys
  sys -->|"Charges cards (HTTPS/REST)"| pay
  sys -->|"Sends receipts (SMTP/API)"| mail
```

## C4 Level 2 — Containers
```mermaid
flowchart TB
  subgraph boundary["Shop Platform (trust boundary)"]
    web["Container: Web app<br/>[Next.js]"]
    api["Container: API<br/>[Spring Boot, modular monolith]"]
    worker["Container: Worker<br/>[Spring Boot, async jobs]"]
    db[("Container: Database<br/>[PostgreSQL 16]")]
    cache[("Container: Cache<br/>[Redis] — only if justified")]
    q[["Container: Queue<br/>[SQS]"]]
  end
  user["Shopper"] --> web --> api
  api --> db
  api --> cache
  api -->|outbox relay| q --> worker --> db
```

## Sequence (with failure branch)
```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant A as API
  participant D as PostgreSQL
  participant P as Payment provider
  C->>A: POST /orders (Idempotency-Key)
  A->>D: INSERT order (status=PENDING) + outbox row [1 tx]
  A->>P: charge (timeout 2s)
  alt success
    P-->>A: 200 charged
    A->>D: UPDATE order status=PAID
    A-->>C: 201 Created
  else timeout / 5xx
    A-->>C: 202 Accepted (status=PENDING)
    Note over A,P: reconciliation job queries provider by idempotency key
  end
```

## ER diagram
```mermaid
erDiagram
  USER ||--o{ ORDER : places
  ORDER ||--|{ ORDER_LINE : contains
  PRODUCT ||--o{ ORDER_LINE : "appears in"
  USER { uuid id PK
         text email UK
         timestamptz created_at }
  ORDER { uuid id PK
          uuid user_id FK
          text status
          bigint total_minor
          int version }
```

## Deployment
```mermaid
flowchart TB
  cdn["CloudFront + WAF"] --> alb["ALB (public subnets, 2 AZs)"]
  subgraph vpc["VPC"]
    subgraph az1["AZ a — private subnets"]
      ecs1["ECS task: api"]
      rdsP[("RDS PostgreSQL primary")]
    end
    subgraph az2["AZ b — private subnets"]
      ecs2["ECS task: api"]
      rdsS[("RDS standby (sync)")]
    end
  end
  alb --> ecs1 & ecs2
  ecs1 & ecs2 --> rdsP
  rdsP -. replication .-> rdsS
```

## State machine
```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> PAID: payment confirmed
  PENDING --> CANCELLED: timeout / user cancel
  PAID --> SHIPPED
  PAID --> REFUNDED
  SHIPPED --> [*]
```
