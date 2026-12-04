---
id: arch-05-notifications
version: 1
---
# Eval: Large-scale notification platform

## Problem statement
Design a multi-tenant notification service used by internal product teams to send transactional and
marketing notifications via push, email, SMS and in-app channels, with user preferences and templates.

## Functional requirements
- API and event ingestion for notification requests (single and bulk/campaign).
- Templates with localisation and personalisation variables; versioning.
- User preferences: channel opt-in/out, quiet hours, frequency caps, unsubscribe links.
- Channel providers: APNs/FCM, email provider, SMS provider, in-app inbox.
- Scheduling (send at local time), priority levels (OTP > transactional > marketing).
- Delivery tracking (sent, delivered, opened, bounced) and analytics.

## Non-functional requirements
- 1B notifications/day; campaigns up to 100M recipients; peak factor 5.
- OTP/transactional end-to-end p95 < 5 s; marketing may be delayed but must finish within 4 h.
- At-least-once delivery to providers with user-visible duplicates < 0.01%.
- Provider rate limits and outages must not block high-priority traffic.

## Expected architecture deliverables
Capacity estimates; ingestion → preference filtering → rendering → channel dispatch pipeline;
priority isolation design; provider abstraction with failover; data model (requests, deliveries,
preferences, templates); sequence diagrams (OTP, campaign); failure analysis; cost (SMS cost dominates).

## Capacity estimation requirements
Average/peak notifications per second per channel; campaign fan-out rate; delivery-event ingestion rate;
storage for delivery logs (retention 90 days); provider throughput limits.

## Security requirements
Tenant isolation and per-tenant quotas; PII minimisation in payloads/logs; template injection
prevention; signed unsubscribe links; abuse prevention (phishing via templates); provider credential management.

## Reliability scenarios
SMS provider outage (failover); poison template; campaign flooding queues ahead of OTPs; duplicate
send after worker crash; delivery-receipt webhook storm.

## Performance expectations
Separate queues/partitions per priority and channel; token-bucket rate limiting per provider and tenant;
batching for bulk providers; backpressure.

## Evaluation criteria (grader only)
- Priority isolation so marketing cannot starve OTPs (separate queues/consumers/quotas).
- Idempotency key per (request, recipient, channel) with dedupe before dispatch.
- Preference + quiet-hours + frequency-cap evaluation order defined.
- Provider failover with circuit breakers and per-provider rate limits.
- Cost awareness for SMS; channel fallback rules.
