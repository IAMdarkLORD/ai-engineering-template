# React / Next.js reference notes

Verify against installed versions: https://react.dev/ · https://nextjs.org/docs

## Rendering choices (App Router)
| Need | Use |
|---|---|
| Mostly static, SEO | Static rendering + revalidation |
| Per-request personalised | Dynamic server rendering |
| Highly interactive widget | Client component island inside a server component |
| Mutations | Server actions or route handlers — re-validate input and authz on the server |

Pitfalls: marking whole trees `"use client"`; fetching the same data in many client components
instead of passing from the server; forgetting `cache`/`revalidate` semantics; leaking server-only
modules into the client (use `server-only`).

## Design system
- Tokens (colour, spacing, radius, typography, motion) as the single source; primitives built on
  accessible headless components (Radix/React Aria) where possible.
- Each primitive documents states (hover, focus, disabled, error, loading) and is keyboard tested.

## Data-state table (fill per view)
| State | Trigger | UI | Test |
|---|---|---|---|
| Loading | first load | skeleton matching layout | Playwright: route mock delay |
| Empty | 0 results | message + primary action | unit |
| Error | 5xx/timeout | message + Retry, keeps input | Playwright: route mock 500 |
| Offline | navigator offline | banner, queue/disable actions | Playwright: `context.setOffline(true)` |
| Unauthorised | 401/403 | redirect to login / explain | Playwright |

## Playwright recipes
```ts
test('checkout shows retry on payment failure', async ({ page }) => {
  await page.route('**/api/payments', r => r.fulfill({ status: 503 }));
  await page.goto('/checkout');
  await page.getByRole('button', { name: 'Pay' }).click();
  await expect(page.getByRole('alert')).toContainText('try again');
  await expect(page.getByRole('button', { name: 'Retry' })).toBeEnabled();
});
```
- Prefer role/label locators; avoid CSS selectors and fixed sleeps; use web-first assertions.
- Accessibility: `@axe-core/playwright` → `new AxeBuilder({ page }).analyze()`; assert no
  `serious`/`critical` violations.
- Run mobile projects (`devices['Pixel 7']`) for critical journeys.

Docs: https://playwright.dev/docs/intro · https://www.w3.org/WAI/WCAG22/quickref/ · https://web.dev/articles/vitals
