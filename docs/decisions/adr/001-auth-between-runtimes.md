# ADR-001: Assistant authenticates to the MCP server with a JWT bearer token

- **Status**: Accepted
- **Date**: 2026-12-17 (updated 2026-12-19: token issuer chosen)
- **Traces to**: R4.1, R4.2, R4.3, S4 (requirements.md)
- **Door type**: Two-way (IAM SigV4 can replace it later, it is a STRETCH item)

## Context
The MCP server runtime must reject unauthenticated calls (R4.1). The assistant
must call it with credentials that allow only that runtime (R4.2). The server
must filter documents by the caller's allowed tags (R4.3), and the model must
never be able to set those tags (design.md section 7).

## Options considered
| Option | Pros | Cons |
|---|---|---|
| A. JWT bearer token (OAuth/JWT) | Supported by `MCPClient(headers=...)` or `auth_provider`. Simplest for the 2-day track. Tags can be a token claim. | Needs a token issuer. |
| B. IAM SigV4 | No token issuer. Uses the IAM role. | Needs a custom signing `httpx.Auth`. Listed as STRETCH. |

## Decision
Option A. The assistant sends `Authorization: Bearer <JWT>`. The server runtime
is configured for JWT authorization on invocation. Allowed tags come from a
token claim, read server-side only.

### Token issuer (decided 2026-12-19): self-managed RS256 JWT, no Cognito
Issuer options compared:

| Issuer | Pros | Cons |
|---|---|---|
| Amazon Cognito (client credentials) | Managed keys and rotation. | Tags only via `scope` (needs a code change in `server/acl.py`), about USD 6 per month per M2M client. |
| **Self-managed RS256 JWT (chosen)** | No change to the app code: the server already verifies RS256 with `JWT_PUBLIC_KEY` and reads `allowed_tags`. | We host the OIDC discovery document and manage the private key. |

How it works (built in `infra/`):
1. `infra/scripts/deploy.sh` creates an RSA 2048 key pair once. The private key is stored in
   Secrets Manager as `suman/docs/jwt-signing-key`. It never enters the CDK app, the images or logs.
2. A small Lambda behind an HTTP API (`suman-docs-oidc`, `suman-docs-oidc-api`) publishes
   `/.well-known/openid-configuration` and `/.well-known/jwks.json` (public key only).
3. Both AgentCore runtimes use a custom JWT authorizer pointing at that discovery URL,
   with allowed audience `suman-docs`. Calls without a valid token are rejected before our code runs.
4. The docs server verifies the token again (`server/acl.py`, `decode_token`) with
   `JWT_PUBLIC_KEY`, `JWT_ISSUER` = the HTTP API URL, `JWT_AUDIENCE=suman-docs`, `JWT_ALGORITHMS=RS256`.
5. `infra/scripts/mint-token.sh public` (or `public,internal`) signs tokens with
   `infra/suman_jwt.py`.

Open items now settled:
- **Tag-claim name**: `allowed_tags` (a list, for example `["public"]` or `["public","internal"]`).
- **Token lifetime**: 1 hour by default (`mint-token.sh <tags> <seconds>` can shorten it).
- **Key id**: `kid` = first 16 hex characters of SHA-256 of the public key (DER), sent in every token header.

## Consequences
- The private key must stay in Secrets Manager. `destroy.sh` deletes it. Rotating means
  deleting the secret and redeploying (new key, new JWKS, old tokens stop working).
- Token and key material stay out of the repo, logs and traces (S5). `deploy.sh` never prints the key.
- Proved offline by `tests/test_infra_jwt.py`: a minted token is accepted with its tags; a token
  from another key, a wrong issuer or an expired token is rejected; the JWKS key matches the token `kid`.
- Not yet proved on AWS: the AgentCore authorizer accepting our discovery document. Checked by
  `infra/scripts/up.sh` smoke tests on the first deploy.
- Moving to SigV4 later (bonus B2) only changes the client auth and the runtime authorizer.

## References
- AgentCore Runtime, inbound authentication with a custom JWT authorizer (OIDC discovery URL, allowed audience/clients):
  https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-oauth.html
- AgentCore Runtime, MCP protocol contract (port 8000, path `/mcp`, stateless streamable HTTP):
  https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-mcp.html
- CloudFormation resource used by the CDK app: `AWS::BedrockAgentCore::Runtime`
  (`AuthorizerConfiguration.CustomJWTAuthorizer`).
