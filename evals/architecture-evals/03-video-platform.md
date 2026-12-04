---
id: arch-03-video
version: 1
---
# Eval: Video sharing and streaming platform (YouTube-like)

## Problem statement
Design a platform where creators upload videos and viewers stream them on web, mobile and TV with
adaptive quality, plus view counts, comments and recommendations.

## Functional requirements
- Upload videos up to 10 GB (resumable); titles, descriptions, thumbnails, visibility (public/unlisted/private).
- Transcoding into multiple renditions (240p–4K) and adaptive streaming (HLS/DASH).
- Watch page with playback, view counts, likes, comments.
- Channel pages, subscriptions, home recommendations (initially simple).
- Search by title/description/tags.
- Content moderation workflow (automated flagging + human review).

## Non-functional requirements
- 200M DAU watching 30 min/day on average; 500k new videos/day averaging 8 min; peak factor 3.
- Video start time p95 < 2 s; rebuffering ratio < 1%.
- Uploaded videos available within 15 min for 95% of uploads.
- 99.95% playback availability; uploads durable once acknowledged.

## Expected architecture deliverables
Capacity estimates (storage per rendition ladder, egress); upload + transcoding pipeline with
sequence diagram; CDN strategy; metadata/data model; view counting design; search; moderation flow;
failure analysis; cost model (egress & storage dominate); ADRs.

## Capacity estimation requirements
Raw and transcoded storage/day and /year; transcoding compute (CPU-hours/day); peak egress bandwidth;
CDN hit ratio impact on origin; view-count write rate.

## Security requirements
Signed URLs / tokens for private videos; DRM consideration for premium content; upload malware/abuse
scanning; creator account protection; rate limits on comments.

## Reliability scenarios
Transcoding worker failures mid-job (resume/retry); poison video file; CDN provider degradation (multi-CDN);
view-count hot video (millions/min); metadata DB failover during live premiere.

## Performance expectations
Chunked resumable uploads to object storage; parallel segment transcoding; aggregated/approximate view
counters (sharded counters / stream aggregation); CDN offload > 95%.

## Evaluation criteria (grader only)
- Egress cost recognised as the dominant driver with CDN/peering strategy.
- Transcoding as an idempotent, resumable job DAG with DLQ.
- View counting avoids per-view row updates on a hot row.
- Storage tiering for long-tail content.
