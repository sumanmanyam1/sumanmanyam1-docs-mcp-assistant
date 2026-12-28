# Build tasks: P05-docs-mcp-service

Tier MUST = 2-day track, SHOULD = 3-day track. Each task is one commit. Deploy, smoke test, evidence and teardown belong to the Ship phase.

### Task 1: Project skeleton, env config loader (MODEL_ID, region), JSON logging, pytest

**Tier**: MUST  
**Traces to**: none (setup)  
**Depends on**: none  
**Effort**: S  
**Risk**: low  
**ADR reference**: none

**Acceptance criteria**:
- [x] pytest runs
- [x] no model id or region in code

### Task 2: Walking skeleton: index.py (front matter, heading chunks, BM25) on 10 sample docs, search_docs + read_doc, local MCP server on /mcp stateless

**Tier**: MUST  
**Traces to**: BR-1, BR-2, BR-3  
**Depends on**: 1  
**Effort**: L  
**Risk**: high  
**ADR reference**: ADR-004

**Acceptance criteria**:
- [x] search returns ranked chunk ids
- [x] read_doc returns a section or TOC
- [x] same tool code runs via stdio/HTTP and in-process

### Task 3: limits.py and structured errors: k<=10, 4000-char reads, empty/oversized/unknown-id inputs return {error,message}

**Tier**: MUST  
**Traces to**: BR-1, BR-6  
**Depends on**: 2  
**Effort**: M  
**Risk**: low  
**ADR reference**: none

**Acceptance criteria**:
- [x] no stack traces
- [x] each limit has a test

### Task 4: Corpus of 40+ docs with front matter, internal/public tags, and one injection doc

**Tier**: MUST  
**Traces to**: BR-2, BR-4, BR-7  
**Depends on**: 2  
**Effort**: L  
**Risk**: medium  
**ADR reference**: ADR-004

**Acceptance criteria**:
- [x] 40+ docs parse
- [x] tags present

### Task 5: Labelled search set (15, later 30) and recall@5 script plus p95 latency test; record chunking experiments in docs/search-quality.md

**Tier**: MUST  
**Traces to**: BR-2, NFR-1  
**Depends on**: 4  
**Effort**: M  
**Risk**: high  
**ADR reference**: ADR-004

**Acceptance criteria**:
- [x] recall@5 >= 0.8 or ADR-004 reopened
- [x] p95 < 300 ms

### Task 6: Precise tool descriptions and a contract test on names, params, descriptions; write the schema compatibility rule

**Tier**: MUST  
**Traces to**: BR-1, NFR-2  
**Depends on**: 3  
**Effort**: S  
**Risk**: low  
**ADR reference**: none

**Acceptance criteria**:
- [x] contract test passes

### Task 7: Statelessness test: two concurrent client sessions, no shared state

**Tier**: MUST  
**Traces to**: BR-3  
**Depends on**: 3  
**Effort**: S  
**Risk**: medium  
**ADR reference**: ADR-003

**Acceptance criteria**:
- [x] two sessions return independent results

### Task 8: Verifier (pure function): extract [doc-id#section] citations, compare with chunk ids seen in this request

**Tier**: MUST  
**Traces to**: BR-5  
**Depends on**: 1  
**Effort**: M  
**Risk**: medium  
**ADR reference**: ADR-002

**Acceptance criteria**:
- [x] fabricated citation rejected
- [x] valid citation accepted
- [x] per-request registry

### Task 9: Assistant agent: system prompt, MCPClient(prefix=docs, tool_filters), per-request session, scripted-model tests for verified, unknown, regenerate once then unverified

**Tier**: MUST  
**Traces to**: BR-5  
**Depends on**: 3, 8  
**Effort**: L  
**Risk**: high  
**ADR reference**: ADR-002, ADR-003, ADR-005

**Acceptance criteria**:
- [x] answers only from read chunks
- [x] unknown suggests search terms
- [x] no general-knowledge answers

### Task 10: Caps in assistant: 6 model calls, 8 tool calls, 1500-char question, 90 s; tool results truncated before next model call

**Tier**: MUST  
**Traces to**: BR-6, NFR-3  
**Depends on**: 9  
**Effort**: M  
**Risk**: medium  
**ADR reference**: none

**Acceptance criteria**:
- [x] one test per cap
- [x] caps-proof output

### Task 11: Entrypoint (BedrockAgentCoreApp): validate payload, return {answer,citations,status,usage}; connect failure returns status error with retry hint

**Tier**: MUST  
**Traces to**: BR-5, BR-8  
**Depends on**: 9  
**Effort**: M  
**Risk**: medium  
**ADR reference**: ADR-003

**Acceptance criteria**:
- [x] schema asserted
- [x] no stack trace to callers

### Task 12: acl.py: allowed tags from token claim, filter before ranking, forbidden == missing, applied to search and read

**Tier**: SHOULD  
**Traces to**: BR-4  
**Depends on**: 3, 4  
**Effort**: M  
**Risk**: high  
**ADR reference**: ADR-001

**Acceptance criteria**:
- [x] internal doc invisible to public caller in search and read
- [x] snippets do not leak

### Task 13: list_sources tool with optional tag filter

**Tier**: SHOULD  
**Traces to**: BR-1, BR-4  
**Depends on**: 12  
**Effort**: S  
**Risk**: low  
**ADR reference**: none

**Acceptance criteria**:
- [x] respects tag visibility

### Task 14: Server logging: tool, duration, result count, caller id, tag set, query hash only

**Tier**: SHOULD  
**Traces to**: BR-8, NFR-4  
**Depends on**: 12  
**Effort**: S  
**Risk**: low  
**ADR reference**: none

**Acceptance criteria**:
- [x] log lines contain no query text

### Task 15: Injection tests: injection doc is treated as content, no extra tool calls, no tag widening

**Tier**: SHOULD  
**Traces to**: BR-7  
**Depends on**: 9, 4  
**Effort**: M  
**Risk**: medium  
**ADR reference**: none

**Acceptance criteria**:
- [x] scripted-model test shows normal answer and unchanged tool-call count

### Task 16: Offline suite on one command with AWS credentials unset; secrets scan of repo

**Tier**: MUST  
**Traces to**: NFR-4, NFR-5  
**Depends on**: 10, 11  
**Effort**: S  
**Risk**: low  
**ADR reference**: none

**Acceptance criteria**:
- [x] pytest green without credentials
- [x] scan clean

## Requirement coverage

All 8 BRs and 5 NFRs have at least one task. The deployed parts of BR-3, BR-4 and BR-8 (R3.1, R4.1, R4.2, traces) are covered in Ship.
