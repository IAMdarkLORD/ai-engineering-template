---
id: arch-02-messaging
version: 1
---
# Eval: Real-time messaging platform (WhatsApp-like)

## Problem statement
Design a mobile messaging service supporting 1:1 and group chats with delivery/read receipts,
online presence and media attachments, usable on unreliable mobile networks.

## Functional requirements
- Phone-number registration and multi-device login (phone + up to 4 linked devices).
- 1:1 and group chats (≤ 1,024 members); text, images, voice notes, documents.
- Message states: sent, delivered, read; typing indicators; last seen/presence (privacy controlled).
- Offline delivery when recipients reconnect; message history sync to new devices.
- Push notifications when the app is backgrounded.
- End-to-end encryption of message content.

## Non-functional requirements
- 500M DAU; 40 messages sent per user per day; peak factor 2.5; 60% of DAU concurrently connected at peak.
- Send-to-deliver latency p95 < 500 ms when both parties are online, same region.
- No message loss once the server acknowledges; per-conversation ordering preserved.
- 99.99% availability for messaging; global users.

## Expected architecture deliverables
Capacity estimates; connection/gateway tier design; message storage and delivery pipeline;
sequence diagrams (send/deliver/ack, offline then reconnect, group fan-out); data model; presence
design; E2EE key distribution overview; multi-region strategy; failure analysis; cost drivers.

## Capacity estimation requirements
Messages/s avg and peak; concurrent persistent connections and connections per gateway node; storage
if messages are stored until delivered vs. retained; media bandwidth; presence update rate.

## Security requirements
E2EE (Signal-protocol-style overview: identity keys, prekeys, sessions; server cannot read content);
metadata minimisation; device linking security; spam/abuse rate limits; account takeover protection.

## Reliability scenarios
Gateway node crash with 1M connections (reconnect storm); network partition between regions; message
broker lag; duplicate delivery after client retry; push provider outage.

## Performance expectations
Persistent connections (WebSocket/MQTT-like) with routing of user → gateway; per-conversation ordering
via sequence numbers; batching of receipts; presence updates throttled/coalesced.

## Evaluation criteria (grader only)
- Idempotent message IDs (client-generated) with dedupe; ack protocol defined end-to-end.
- Ordering scoped per conversation, not global.
- Connection registry and reconnect storm mitigation (jittered backoff).
- Store-and-forward for offline recipients with TTL; group fan-out strategy for large groups.
- E2EE implications acknowledged (server-side search impossible, multi-device key handling).
