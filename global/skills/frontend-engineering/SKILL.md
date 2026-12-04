---
name: frontend-engineering
description: Build and review web frontends with React and Next.js — component architecture, state management, design systems, responsive mobile-first layouts, accessibility (WCAG 2.2 AA), API integration, loading/empty/error/retry states, browser performance (Core Web Vitals), frontend security and Playwright user-journey tests. Use when creating or changing UI, pages, components, client data fetching, or reviewing frontend code.
argument-hint: "[page, component or journey]"
---

# Frontend Engineering

Optimise for **usability, consistency, accessibility and performance** — not for looking impressive in
a screenshot. A beautiful page that fails keyboard users, flashes on slow networks or breaks on error is
not done.

## Defaults (adapt to the repo)
React 19 + Next.js (App Router) + TypeScript strict; server components by default, client components
only where interactivity requires; TanStack Query for client-side server state; React Hook Form + zod
for forms; CSS via the project's system (Tailwind or CSS modules); Vitest + Testing Library for units;
Playwright for journeys. Check `package.json` versions before using version-specific APIs.

## Workflow
1. **Start from the journey** (from the PRD): who, which device, what goal, what can go wrong.
2. **Sketch states before pixels.** For every data-driven view define: loading (skeleton, no layout
   shift), empty (explains + next action), error (human message + retry + support path), partial,
   success, offline/slow, unauthorised, and optimistic-update rollback.
3. **Component architecture.** Split into: route/page (data loading, composition) → feature
   components (behaviour) → design-system primitives (presentational, accessible). Props down,
   events up; colocate state with the lowest common owner.
4. **State management decision:**
   - Server data → server components or TanStack Query (cache, retries, invalidation). Do not copy
     server data into global stores.
   - URL state (filters, pagination, tabs) → search params.
   - Form state → form library.
   - Small shared UI state → context; complex client state → Zustand/Redux Toolkit only when needed.
5. **API integration.** Typed client generated from OpenAPI where possible; centralised error
   mapping; timeouts and abort on unmount/navigation; idempotency keys for retried submits; disable
   double-submit; never trust client-side validation alone.
6. **Accessibility** (WCAG 2.2 AA): semantic HTML first, labels for inputs, focus management on route
   change and dialogs, visible focus, keyboard operable, colour contrast ≥ 4.5:1, `prefers-reduced-motion`,
   ARIA only when semantics are insufficient. Test with Playwright + axe and a keyboard pass.
7. **Responsive/mobile-first:** design at 360 px first; fluid layouts; touch targets ≥ 24×24 CSS px
   (44 recommended); test 360/768/1280 widths.
8. **Performance budget:** LCP < 2.5 s, INP < 200 ms, CLS < 0.1 at p75 on mid-range mobile. Use
   `next/image`, font optimisation, code splitting, avoid large client bundles, stream with Suspense,
   cache with correct revalidation. Measure (Lighthouse, Web Vitals, bundle analyzer) — don't guess.
9. **Security:** no secrets in client bundles (`NEXT_PUBLIC_*` is public); avoid
   `dangerouslySetInnerHTML` (sanitize with DOMPurify if unavoidable); CSP headers; httpOnly secure
   SameSite cookies for sessions; CSRF protection for cookie auth; validate redirects; server actions
   must re-check authz.
10. **Test:** component tests for logic/states; Playwright for critical journeys incl. error/retry and
    mobile viewport; visual checks only for the design system.

## Deliverables
Components + tests (unit + Playwright journeys) + evidence; for new flows a short UX state table.

## Quality checklist
- [ ] Every async view has loading, empty, error-with-retry and success states.
- [ ] Keyboard-only and screen-reader basics pass; axe reports no serious violations.
- [ ] Works at 360 px; no horizontal scroll; touch targets adequate.
- [ ] No layout shift from loading; images sized; fonts optimised.
- [ ] Server data not duplicated in global client stores; URL holds shareable state.
- [ ] No secrets or unsafe HTML; authz enforced server-side.
- [ ] Consistent with the design system (tokens, spacing, typography) — no one-off styles.
- [ ] Playwright journey for each critical path passes, with output shown.

## References
- `references/react-nextjs.md` — patterns, pitfalls, testing recipes.
