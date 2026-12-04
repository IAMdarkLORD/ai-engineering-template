# {{PROJECT_NAME}}

> One-paragraph description of what this product does and for whom.

## Status
Early development. See `docs/product/PRD.md` for scope and `docs/architecture/` for design decisions.

## Getting started
<!-- Prerequisites, how to run locally, how to run tests. -->
```bash
scripts/verify.sh fast   # format, lint, unit tests, secret scan
scripts/verify.sh full   # build + all tests
```

## Engineering
This project was created from ai-engineering-template (see `.template-lock.json`). Claude Code
configuration lives in `CLAUDE.md` and `.claude/`; quality gates in `scripts/claude-hooks/`.
