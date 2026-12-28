---
title: Internal Canary Rollout Abort Thresholds
tags: [internal, devops]
updated: 2026-10-01
---
# Automatic Rollback Triggers

Canary deployments running at 5% traffic abort automatically if HTTP 5xx error rate exceeds 0.3% or p99 latency climbs more than 40% above baseline over 3 minutes.

## Manual Override

Only release engineering leads may bypass a canary abort after documenting the anomaly in the deployment log.
