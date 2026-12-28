---
title: Corpus Backup and Version Control
tags: [public, operations]
updated: 2026-09-11
---
# Source of Truth

Markdown documents live in Git alongside application code, with YAML front matter recording `title`, `tags`, and `updated` ISO dates.

## Rollback Procedure

To restore a previous documentation revision, revert the commit in Git, rebuild the MCP server container image, and redeploy the runtime.
