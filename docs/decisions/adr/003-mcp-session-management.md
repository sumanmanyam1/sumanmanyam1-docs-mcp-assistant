# ADR-003: One MCP client session per request

- **Status**: Accepted
- **Date**: 2026-12-17
- **Traces to**: R3.2, R5.1, R6.2, design.md section 5 (decision 3)
- **Door type**: Two-way

## Context
The assistant runtime may serve several requests, and the server is stateless
(R3.2). Tokens carry the caller's tags (ADR-001), and the verifier registry is
per request (ADR-002).

## Options considered
| Option | Pros | Cons |
|---|---|---|
| A. New session per request | Stateless. No stale tokens or shared state between callers. Simple to test. | Small connection cost per request. |
| B. Reuse one session | Faster. | Must handle token expiry, dropped connections, concurrent requests. Risk of tag or state leaking between callers. |

## Decision
Option A. Open the `MCPClient` at the start of each request and close it at the end.

## Consequences
- Each request uses the caller's own token, so tags cannot leak between callers.
- Extra connect time counts against the 90 s request cap.
- Connect failure returns `{status: "error"}` with a retry hint, no stack trace (design.md section 6).
- Test with two concurrent requests that use different tag sets.
