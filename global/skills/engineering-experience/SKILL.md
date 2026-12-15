---
name: engineering-experience
description: Retrieve curated engineering experience entries from the global library by tags or query — fan-out strategies, outbox, cache stampedes, hot keys, idempotency, migrations, rate limits — without loading the entire library. Use when designing feeds, payments, messaging, databases, caching, or reliability-sensitive flows, or when the orchestrator needs proven patterns with validation status.
argument-hint: "[tags or topic]"
---

# Engineering experience retrieval

Library lives in the template repo at `global/experience/` (installed to `~/.claude/` is **not** used;
resolve via `$AI_ENGINEERING_TEMPLATE/global/experience/`).

## Retrieval steps

1. Parse `$ARGUMENTS` into tags (comma-separated) or a short query string.
2. Run:
   ```
   python3 $AI_ENGINEERING_TEMPLATE/scripts/engineering/cli.py --template $AI_ENGINEERING_TEMPLATE experience --tags feed,cache
   ```
   or with `--query "transactional outbox"`.
3. For each hit, read **only** the listed `path` file under `global/experience/`.
4. Present: problem, failure scenario, recommended solution, when not to use, validationStatus.
5. If `validationStatus` is `PROPOSED`, label as **unverified** — do not treat as established fact.

## Promotion (project lessons → global)

When verification finds a reusable lesson:

1. Write `docs/engineering/lessons/<slug>.md` with evidence.
2. Propose a global entry with `validationStatus: PROPOSED` only after human review.
3. Never auto-promote to `VERIFIED` without authoritative references or reproducible tests.

## Index maintenance

`global/experience/index.json` lists `id`, `path`, `tags`, `validationStatus`, `summary`.
Template verify ensures every index path exists.