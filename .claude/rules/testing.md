---
paths:
  - "**/src/test/**"
  - "**/*Test.java"
  - "**/*IT.java"
  - "**/*.test.ts"
  - "**/*.test.tsx"
  - "**/*.spec.ts"
  - "**/tests/**"
  - "**/test_*.py"
---
# Test rules

- Never delete, skip, disable or loosen a failing test to get green without explicit user approval.
- Never change an expected value to match buggy output.
- Deterministic tests: injected clock, seeded randomness, no sleeps (await conditions).
- One behaviour per test; name it after the behaviour or the acceptance criterion / bug ID.
- Bug fixes start with a failing regression test.
