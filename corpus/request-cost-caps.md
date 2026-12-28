---
title: Request Execution Caps and Budgets
tags: [public, finops, safety]
updated: 2026-10-04
---
# Runtime Guardrails

To control latency and Bedrock token spend, enforce hard per-request caps: 6 model calls, 8 tool calls, 10 search results, 4,000 characters per document read, 1,500 characters per question, and a 90-second wall-clock timeout.

## AWS Budget Alerts

Configure an AWS Budgets cap of USD 10 with alerts at 50%, 80%, 100% actual spend and 100% forecasted spend before the first deployment.
