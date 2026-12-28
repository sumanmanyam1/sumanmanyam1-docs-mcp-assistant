---
title: IAM Least Privilege Policy Guide
tags: [public, security, aws]
updated: 2026-09-29
---
# Scoping Rules

Never attach wildcard `*` actions on `*` resources to runtime execution roles. Scope Bedrock `InvokeModel` permissions to the configured region and model family, and scope CloudWatch logs to the service log group ARN.

## Tagging Standard

Tag every provisioned AWS resource with `course-project=p05-docs-mcp-service` so teardown verification can confirm zero leftover resources.
