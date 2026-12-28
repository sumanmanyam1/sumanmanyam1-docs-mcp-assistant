---
title: Internal Production Break-Glass Access
tags: [internal, security, aws]
updated: 2026-10-06
---
# Emergency Elevation

Break-glass IAM role `arn:aws:iam::000000000000:role/BreakGlassAdmin` may only be assumed with hardware MFA and a mandatory Jira incident ticket ID.

## Automatic Revocation

Session duration is hard-capped at 1 hour and triggers an immediate security team Slack alert on `AssumeRole`.
