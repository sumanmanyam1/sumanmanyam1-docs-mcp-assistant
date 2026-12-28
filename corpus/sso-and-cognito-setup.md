---
title: Cognito User Pool and Client Credentials
tags: [public, security, auth]
updated: 2026-10-07
---
# OAuth Machine-to-Machine Flow

Use an Amazon Cognito app client with client credentials grant or custom Lambda pre-token generation to mint scoped JWT bearer tokens for internal agents.

## Custom Tag Claims

Configure the token issuer to include the `allowed_tags` claim so the MCP server can enforce document visibility without trusting tool arguments.
