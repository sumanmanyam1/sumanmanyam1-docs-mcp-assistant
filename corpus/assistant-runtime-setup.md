---
title: Assistant Runtime Configuration
tags: [public, agentcore, deployment]
updated: 2026-10-12
---
# HTTP Protocol Entrypoint

The assistant runtime exposes an HTTP entrypoint on port `8080` using `BedrockAgentCoreApp`. It reads `MODEL_ID`, `AWS_REGION`, and `MCP_SERVER_URL` from environment variables.

## Session Lifecycle

Open a fresh `MCPClient` session per incoming request so caller credentials and visibility scopes remain isolated across concurrent users.
