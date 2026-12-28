---
title: Runtime Health Checks and Ping Probes
tags: [public, operations]
updated: 2026-09-19
---
# HTTP Ping Endpoint

`BedrockAgentCoreApp` automatically serves `/ping` to report `Healthy` or `HealthyBusy` status to the control plane.

## Readiness Timing

Keep startup synchronous work minimal so `/ping` responds with HTTP 200 within 5 seconds of container launch.
