---
title: Citation Verification Rules
tags: [public, agents, safety]
updated: 2026-10-09
---
# Grounding Requirement

Answers must cite every factual claim using `[doc-id#section]` format, where the cited chunk ID was actually retrieved via `read_doc` during the same request.

## Regeneration Fallback

If the deterministic verifier detects an ungrounded citation, regenerate the response once with explicit feedback; a second failure returns status `unverified`.
