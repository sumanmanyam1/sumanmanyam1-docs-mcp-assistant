---
title: MCP Server Deployment on AgentCore Runtime
tags: [public, agentcore, deployment]
updated: 2026-10-12
---
# Container Contract

MCP protocol servers deployed to AgentCore Runtime must listen on `0.0.0.0:8000` and expose the Streamable HTTP endpoint at `/mcp` with stateless HTTP enabled.

## Startup Indexing

Bake static documentation files into the container image and build the keyword index during process initialization so cold starts stay under 2 seconds.
