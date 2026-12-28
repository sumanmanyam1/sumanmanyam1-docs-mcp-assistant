---
title: JWT Bearer Authentication Standard
tags: [public, security, auth]
updated: 2026-10-03
---
# Overview

Service-to-service HTTP calls use short-lived JSON Web Tokens passed in the `Authorization: Bearer <token>` header.

## Required Claims

Every token must include `sub` (caller identifier), `iss` (trusted issuer URL), `aud` (target service URI), `exp` (maximum 1 hour lifetime), and `allowed_tags` (list of document visibility scopes).

## Token Refresh

Clients must refresh bearer tokens when remaining lifetime drops below 5 minutes and never cache decoded claims across distinct callers.
