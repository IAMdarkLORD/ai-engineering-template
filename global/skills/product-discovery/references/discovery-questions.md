# Discovery question bank

Pick the 5–8 questions with the highest impact on scope, architecture or risk. Don't ask what you can
reasonably assume — state an assumption instead.

## Problem & value
- Who has this problem today and how do they solve it now? What do they hate about that?
- What single outcome would make this product a success in 6 months? How is it measured?
- Is this B2C, B2B (single- or multi-tenant), internal, or a marketplace (two-sided)?

## Users & scale
- Expected users at launch, at 12 months, and best case? DAU/MAU ratio?
- Geographic distribution (single region vs global)? Peak hours or event-driven spikes (sales, live events)?
- Read-heavy or write-heavy? Typical content size (text, images, video)?

## Money, data & compliance
- Does it handle payments, personal data, health data, children's data? Which jurisdictions?
- Data retention and deletion requirements (GDPR right to erasure)?
- What data must never be lost (RPO) and how long can the service be down (RTO)?

## Constraints
- Budget ceiling for infrastructure per month? Team size and skills?
- Deadline or launch event? Mandated technology or cloud?
- Existing systems to integrate (identity provider, ERP, CRM, payment gateway)?

## Experience
- Platforms: web, iOS, Android, desktop? Offline support needed?
- Accessibility and localisation needs?
- Notifications: email, push, SMS, in-app?

## Risk
- What is the worst thing that could happen (fraud, data leak, double booking, outage at peak)?
- Which part are you least sure about?

## Typical defaults when unanswered (label as ASSUMPTION)
| Item | Default assumption |
|---|---|
| Availability | 99.9% monthly for MVP |
| Latency | p95 < 300 ms for API reads, < 800 ms for writes |
| Region | Single region, multi-AZ |
| Peak factor | Peak RPS = 3–5 × average RPS |
| Accessibility | WCAG 2.2 AA |
| Retention | User data until account deletion + 30 days; logs 30 days |
