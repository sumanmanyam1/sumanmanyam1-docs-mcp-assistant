---
title: Structured Error Handling Guidelines
tags: [public, architecture]
updated: 2026-09-15
---
# No Stack Traces

Public HTTP endpoints and MCP tools must never return Python tracebacks or internal filesystem paths to callers. Return structured `{error, message}` objects instead.

## Upstream Connection Failures

When the assistant cannot reach the MCP server, return `status: "error"` with a concise retry hint and log the underlying exception type internally.
