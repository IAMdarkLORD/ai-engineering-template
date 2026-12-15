# Engineering reference index

Which authoritative source to consult for which topic. Prefer official documentation and check the
version you actually use. These are links and focused pointers — not copies of the material.

| Topic | Primary sources | Use it for |
|---|---|---|
| Claude Code configuration | https://code.claude.com/docs/en/overview · `/skills`, `/sub-agents`, `/hooks`, `/settings`, `/memory`, `/plugins` pages | Skill/agent frontmatter, hook events and I/O, permission rule syntax, CLAUDE.md and rules loading |
| Claude Code plugins | https://code.claude.com/docs/en/discover-plugins · https://github.com/anthropics/claude-plugins-official · https://github.com/anthropics/knowledge-work-plugins (`engineering`) | Installing/vetting plugins and marketplaces |
| Engineering orchestration (this template) | `docs/engineering-system/README.md` (template repo only) · `docs/engineering/` · `/engineering-orchestrator` | Persistent lifecycle state and decision authority |
| Agentic dev workflow | Superpowers — https://github.com/obra/superpowers | TDD, planning, systematic debugging, code-review loops |
| Architecture modelling | C4 model — https://c4model.com/ | Context/container/component diagrams, notation |
| Architecture patterns | Martin Fowler — https://martinfowler.com/architecture/ · https://martinfowler.com/articles/patterns-of-distributed-systems/ · microservices.io — https://microservices.io/patterns/ | Monolith-first, strangler fig, sagas, outbox, distributed-systems patterns |
| Cloud architecture | AWS Well-Architected Framework — https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html | Six pillars review (operational excellence, security, reliability, performance, cost, sustainability) |
| Reliability / SRE | Google SRE Book & Workbook — https://sre.google/books/ | SLIs/SLOs, error budgets, burn-rate alerts, incident response, postmortems |
| Application security | OWASP ASVS — https://owasp.org/www-project-application-security-verification-standard/ · Top 10 — https://owasp.org/Top10/ · API Security Top 10 — https://owasp.org/API-Security/ · Cheat Sheets — https://cheatsheetseries.owasp.org/ | Security requirements by level, review checklists, fixes |
| Java platform | https://docs.oracle.com/en/java/javase/ · https://openjdk.org/jeps/ | Language/JVM features (virtual threads, records), version specifics |
| Spring Boot | https://docs.spring.io/spring-boot/ · https://docs.spring.io/spring-framework/reference/ · https://docs.spring.io/spring-modulith/reference/ | Auto-config, transactions, testing slices, observability, modularity |
| PostgreSQL | https://www.postgresql.org/docs/current/ | Indexes, MVCC & locking, isolation, partitioning, EXPLAIN, replication |
| MongoDB | https://www.mongodb.com/docs/manual/ | Data modelling, indexes (ESR), read/write concerns, sharding |
| Redis | https://redis.io/docs/latest/ | Data types, eviction, persistence, clustering |
| Apache Kafka | https://kafka.apache.org/documentation/ | Partitions, delivery semantics, idempotent producer, consumer groups, EOS |
| Camunda | https://docs.camunda.io/ | BPMN orchestration, long-running processes, sagas |
| OpenTelemetry | https://opentelemetry.io/docs/ | Instrumentation, context propagation, collector pipelines, semantic conventions |
| Prometheus | https://prometheus.io/docs/ | Metric types, PromQL, alerting rules, histogram best practices |
| Grafana | https://grafana.com/docs/grafana/latest/ | Dashboards, alerting |
| Load testing | Grafana k6 — https://grafana.com/docs/k6/latest/ | Executors, thresholds, scenarios, result analysis |
| E2E testing | Playwright — https://playwright.dev/docs/intro | Locators, auto-waiting, network mocking, tracing, accessibility checks |
| Integration testing | Testcontainers — https://testcontainers.com/ · https://java.testcontainers.org/ | Real dependencies in tests, Spring `@ServiceConnection` |
| Frontend | React — https://react.dev/ · Next.js — https://nextjs.org/docs · WCAG 2.2 — https://www.w3.org/WAI/WCAG22/quickref/ · web.dev Core Web Vitals | Components, rendering strategies, accessibility, performance |
| Infrastructure as code | Terraform — https://developer.hashicorp.com/terraform/docs · AWS provider docs | Modules, state, plan/apply workflow |
| Containers | Docker docs — https://docs.docker.com/ · Spring Boot container images guide | Multi-stage builds, security, layering |
| CI/CD | GitHub Actions — https://docs.github.com/actions · security hardening guide | Workflow syntax, OIDC to cloud, pinning, permissions |

## How to use
1. Skills and agents cite these sources; when a recommendation depends on a version (Spring Boot 3.x vs 4.x,
   PostgreSQL 16 vs 17, Kafka KRaft), check the corresponding versioned page before acting.
2. Record decisions that depend on a source in an ADR with the link and the version consulted.
3. Add new sources here with the topic they serve; keep summaries short and link to the original.
