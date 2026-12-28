---
title: Strands MCPClient Prefixing and Tool Filters
tags: [public, agents, mcp]
updated: 2026-10-08
---
# Tool Namespace Prefixing

Initialize `MCPClient` with `prefix="docs"` and `tool_filters={"allowed": ["search_docs", "read_doc", "list_sources"]}` so only approved documentation tools are exposed as `docs_*`.

## Why Filtering Matters

Allow-listing prevents unexpected server tools from consuming model context tokens or bypassing client security policies.
