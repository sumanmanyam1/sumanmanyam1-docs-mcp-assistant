---
title: Local Development and Testing Workflow
tags: [public, developer-guide]
updated: 2026-10-11
---
# Running Offline Tests

Run `pytest` with AWS credential environment variables unset (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) to ensure unit and scripted-agent tests work completely offline.

## Local Server Modes

Start the MCP server in `streamable-http` mode on port 8000 for HTTP client debugging, or `stdio` mode for local CLI inspector testing.
