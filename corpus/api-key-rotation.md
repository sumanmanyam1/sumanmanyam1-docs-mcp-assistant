---
title: API Key Rotation Guide
tags: [public, security, auth]
updated: 2026-10-01
---
# Overview

Service API keys expire automatically after 90 days. Teams should rotate keys proactively at 75 days to prevent outage windows.

## Rotate Steps

1. Generate a new secondary key using `ops-cli keys create --service <name> --ttl 90d`.
2. Deploy the new key to your runtime secret store and verify traffic succeeds for 15 minutes.
3. Revoke the old key with `ops-cli keys revoke --key-id <old-id>`.

## Emergency Compromise

If an API key is exposed in logs or source control, immediately run `ops-cli keys revoke --key-id <id> --force` and audit recent request IDs in CloudTrail.
