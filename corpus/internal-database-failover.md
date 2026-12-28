---
title: Internal Aurora Global Failover Runbook
tags: [internal, operations, databases]
updated: 2026-10-05
---
# Regional Promotion

To promote the `ap-south-1` secondary Aurora cluster during a primary region outage, verify replication lag is under 5 seconds and execute `aws rds failover-global-cluster`.

## Connection Draining

Update Route53 weighted internal DNS records and verify all pgbouncer pools reconnect to the new writer endpoint within 45 seconds.
