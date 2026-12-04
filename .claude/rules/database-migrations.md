---
paths:
  - "**/db/migration/**"
  - "**/migrations/**"
  - "**/*.sql"
  - "**/changelog/**"
---
# Database migration rules

- Never edit a migration that has been committed/applied — add a new one.
- Flyway naming: `V<version>__<description>.sql` (e.g. `V7__add_order_status_index.sql`).
- Backward compatible (expand → migrate → contract) so N-1 application code keeps working.
- PostgreSQL on large tables: `CREATE INDEX CONCURRENTLY` (non-transactional migration),
  FKs `NOT VALID` then `VALIDATE CONSTRAINT`, set `lock_timeout`; batch backfills.
- DROP / TRUNCATE / type changes / renames require explicit user approval and a rollback note.
- Use the `database-reviewer` agent for schema changes; `scripts/verify.sh migrations` reviews all files.
