---
title: API Gateway Rate Limiting Policy
tags: [public, networking, reliability]
updated: 2026-09-28
---
# Quotas by Tier

Standard callers are limited to 120 requests per minute with a burst allowance of 30 requests. Batch ingestion pipelines may request 600 requests per minute.

## Handling 429 Responses

When the gateway returns HTTP 429 Too Many Requests, honor the `Retry-After` header and apply exponential backoff with jitter up to 3 attempts.
