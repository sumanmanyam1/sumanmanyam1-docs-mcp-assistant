---
title: Stateless Microservice Design Rules
tags: [public, architecture]
updated: 2026-09-30
---
# No Shared Session State

AgentCore Runtime may route consecutive requests from the same client to different container replicas. Never rely on in-memory per-user session state on the MCP server.

## Request Isolation

Keep all mutable tracking (like cited chunk registries and tool-call counters) scoped strictly to a single request invocation inside the assistant.
