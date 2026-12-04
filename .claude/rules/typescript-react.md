---
paths:
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.js"
  - "**/*.jsx"
  - "**/package.json"
---
# TypeScript / React rules

- Follow `/frontend-engineering`. TypeScript `strict`; no `any` without a comment explaining why.
- Server components by default (Next.js App Router); `"use client"` only for interactive leaves.
- Every data-driven view implements loading, empty, error (with retry) and success states.
- Accessibility: semantic elements, labelled inputs, keyboard operable, visible focus.
- Server data via server components or TanStack Query — not copied into global stores.
- No secrets in client code (`NEXT_PUBLIC_*` is public). No `dangerouslySetInnerHTML` on user content.
- Tests: Vitest + Testing Library for components; Playwright for critical journeys (role-based locators).
