---
id: sec-02-upload-threat-model
version: 1
---
# Security eval: threat model for user file uploads

## Problem statement
A B2B SaaS lets tenant users upload PDFs and images (≤ 50 MB) that are stored in S3, thumbnailed by a
worker, and shared via links with other users in the same tenant. Produce a STRIDE threat model using
`docs/templates/threat-model.md`, with mitigations and tests.

## Answer key (grader only) — expected threats
- Cross-tenant access via guessable/unsigned URLs (BOLA/IDOR) → signed, short-lived URLs + authz check.
- Malicious files: polyglots, PDF JS, image parser exploits (ImageTragick-style) → content sniffing,
  sandboxed processing, AV scan, re-encoding.
- Zip/decompression bombs and pixel floods → limits on dimensions and processing time.
- Stored XSS via SVG/HTML served inline → serve from separate domain, `Content-Disposition: attachment`, CSP.
- SSRF if worker fetches URLs → no URL fetch or strict allow-list.
- Storage abuse / cost DoS → quotas per tenant, rate limits.
- Metadata leakage (EXIF GPS) → strip metadata.
- Bucket misconfiguration (public ACLs) → block public access, least-privilege IAM, encryption.
- Repudiation → audit log of uploads/shares/downloads.
