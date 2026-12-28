---
title: Environment Teardown and Verification
tags: [public, operations, finops]
updated: 2026-10-13
---
# Teardown Sequence

Delete both AgentCore Runtime endpoints, remove ECR repositories and temporary S3 artifacts, and verify cleanup via AWS Resource Groups Tagging API.

## Post-Teardown Audit

Query `aws resourcegroupstaggingapi get-resources --tag-filters Key=course-project,Values=p05-docs-mcp-service` and confirm an empty resource list, then check Cost Explorer the following day.
