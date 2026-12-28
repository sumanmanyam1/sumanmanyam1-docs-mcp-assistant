---
title: Tool Schema Versioning and Compatibility
tags: [public, architecture, mcp]
updated: 2026-10-06
---
# Backward Compatibility Rule

Tool schemas carry a semantic `schema_version` field. Adding optional response fields or optional tool parameters is backward-compatible and keeps the major version unchanged.

## Breaking Changes

Renaming parameters, removing fields, or changing required parameter types requires incrementing the major schema version and running contract tests.
