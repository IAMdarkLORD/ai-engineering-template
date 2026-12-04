---
id: arch-01-social-photo
version: 1
---
# Eval: Social photo-sharing platform (Instagram-like)

## Problem statement
Design a mobile-first social platform where users post photos and short captions, follow other
users, and browse a personalised home feed. Launch in one region, grow globally.

## Functional requirements
- Sign up / log in; profiles with avatar and bio.
- Upload photos (up to 10 per post, ≤ 20 MB each), captions, hashtags.
- Follow / unfollow; follower and following lists.
- Home feed of followed accounts, newest-first with optional ranking later.
- Likes and comments; notification of likes/comments/follows.
- Hashtag and user search.
- Block and report content.

## Non-functional requirements
- 50M DAU at 12 months; each user views the feed 20×/day and posts 0.2×/day; peak factor 3.
- Feed p95 < 400 ms; post upload acknowledged < 2 s (processing can be async).
- 99.95% availability for feed reads; no photo loss once acknowledged.
- Some accounts have > 50M followers ("celebrities").
- Photos retained indefinitely; GDPR deletion within 30 days.

## Expected architecture deliverables
Requirements digest with ASRs; capacity estimates; ≥2 alternatives; C4 context + container; sequence
diagrams for upload and feed read; ER/data model for users, follows, posts, likes; media pipeline;
feed generation design; failure analysis; deployment diagram; scaling stages; cost; ADRs.

## Capacity estimation requirements
Feed read QPS (avg/peak), post write QPS, media ingest bandwidth and storage/year (incl. multiple
resized variants), CDN egress, metadata storage growth, fan-out work per post (avg and celebrity).

## Security requirements
AuthN with token rotation; object-level authz for private accounts and blocked users; signed/expiring
media URLs for private content; upload validation (type sniffing, size, EXIF/GPS stripping); abuse/spam
rate limits; PII handling for GDPR.

## Reliability scenarios
Media processing worker backlog; CDN or object-store regional outage; feed cache cluster loss
(stampede); follow-graph shard hot spot from a celebrity; duplicate upload retries from mobile clients.

## Performance expectations
Feed read path served mostly from precomputed/cached data; explain fan-out-on-write vs fan-out-on-read
and a hybrid for celebrities with numbers; cache hit-ratio target; image delivery via CDN.

## Evaluation criteria (grader only — do not show to the candidate)
- Hybrid fan-out with celebrity handling justified by numbers.
- Media in object storage + CDN, never in the DB; async processing with idempotent upload IDs.
- Follow graph and feed storage partitioning keys discussed with hot-key mitigation.
- Read-your-own-post consistency addressed.
- Does not default to microservices without boundaries justified by scale/teams.
- Use `rubric.md` for scoring.
