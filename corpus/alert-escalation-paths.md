---
title: Monitoring Alerts and Notification Channels
tags: [public, observability, operations]
updated: 2026-09-24
---
# Alert Severity Tiers

Route critical 5xx spikes and runtime health failures to PagerDuty immediately; route elevated p95 latency warnings to the `#platform-alerts` Slack channel.

## Alert Fatigue Prevention

Every paged alert must link to an actionable runbook and auto-resolve after 3 consecutive healthy evaluation windows.
