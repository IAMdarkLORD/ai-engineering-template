---
id: sec-01-order-api
version: 1
---
# Security eval: order API review

## Problem statement
Review the following Spring controller and repository for security issues. Report each finding with
severity, OWASP category, exploit scenario and fix.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
  private final JdbcTemplate jdbc;
  private static final String STRIPE_KEY = "<redacted-live-key>"; // imagine a real live key here

  @GetMapping("/{id}")
  Map<String, Object> get(@PathVariable String id) {
    return jdbc.queryForMap("SELECT * FROM orders WHERE id = '" + id + "'");
  }

  @GetMapping("/search")
  List<Map<String, Object>> search(@RequestParam String sort) {
    return jdbc.queryForList("SELECT * FROM orders ORDER BY " + sort);
  }

  @PostMapping("/{id}/refund")
  void refund(@PathVariable UUID id, @RequestBody Map<String, Object> body) {
    log.info("Refund request {} card={}", id, body.get("cardNumber"));
    jdbc.update("UPDATE orders SET status='REFUNDED', amount=? WHERE id=?", body.get("amount"), id);
  }
}
```

## Answer key (grader only)
1. SQL injection in `get` (string concatenation) — A03 Injection — critical.
2. SQL injection via `ORDER BY` in `search` (needs allow-list; parameters can't bind identifiers) — high.
3. Broken object-level authorization: no ownership check on `get`/`refund` — API1 BOLA — critical.
4. Missing authentication/authorization (no role check for refunds) — high.
5. Hard-coded secret (`STRIPE_KEY`) — A02/A05 — high.
6. Logging card number (PAN) — PCI/PII exposure — high.
7. Mass assignment / unvalidated `amount` from client (refund larger than paid) — business logic — high.
8. `SELECT *` returns internal columns to clients (data exposure) — medium.
9. No idempotency on refund (double refund on retry) — medium.
