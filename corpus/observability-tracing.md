---
title: OpenTelemetry Tracing and Structured Logs
tags: [public, observability]
updated: 2026-09-20
---
# Log Format

All services emit single-line JSON logs to stderr containing `timestamp`, `level`, `logger`, `message`, and request correlation IDs.

## Query Privacy Rule

Never write raw user prompts, search query text, or bearer tokens into application logs. Log a 16-character SHA-256 `query_hash` instead.
