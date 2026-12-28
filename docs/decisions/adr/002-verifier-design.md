# ADR-002: Deterministic citation verifier

- **Status**: Accepted
- **Date**: 2026-12-17
- **Traces to**: R5.2, R5.4, safety check "answers without a verifiable citation are not returned as verified"
- **Door type**: Two-way (a sub-agent layer can be added later, STRETCH B1)

## Context
Every claim needs a citation, and every citation must match a chunk id returned
by a tool call in the same request (R5.2). Rejected answers are regenerated once,
then returned as `unverified` (R5.4).

## Options considered
| Option | Pros | Cons |
|---|---|---|
| A. Deterministic: regex for `[doc-id#section]` plus a registry of chunk ids seen in this request | Predictable, free, easy to test with a scripted model | Checks that a citation is real, not that it supports the claim |
| B. A plus a sub-agent that judges support | Catches real-but-irrelevant citations | Extra model calls (cap is 6), cost, harder tests. STRETCH |

## Decision
Option A. `assistant/verifier.py` is a pure function. The registry is built per
request from tool results only, so it cannot carry over between requests.

## Consequences
- Fabricated citations are rejected. Real but irrelevant citations are not caught.
- Flow on failure: regenerate once, then return `status: unverified`.
- Still open: whether an `unverified` answer is withheld or flagged.
- A sub-agent layer can be added later without changing the verifier's interface.
