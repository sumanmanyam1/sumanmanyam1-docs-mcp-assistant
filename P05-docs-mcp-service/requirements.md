# P05 Documentation service over MCP: requirements

Common requirements C1-C9 apply. **[offline]** = offline tests, **[deployed]** = proved on AgentCore.

## 1. Introduction

A team keeps its internal documentation as Markdown. This project builds (1) an **MCP server** that exposes search and read tools over that corpus, hosted in AgentCore Runtime with the MCP protocol, and (2) a **documentation assistant agent**, hosted in a second Runtime, that uses the server through an MCP client and answers questions with verified citations. Two services, one contract between them.

**Learning goals:** MCP servers, clients, prefix and filters (L3), context management (L8), agents as tools (L10), AgentCore deployment (L14).

## 1a. Scope tiers (what fits in 2 and 3 days)

Fixed work for every project (deploy, smoke test, evidence, teardown, documents) is 5-8 h on top of the build time, see `../../FEASIBILITY-REVIEW.md`. Times are estimates for a student who finished the course and uses Kiro-cli; add about 3 h for the first project (first AgentCore deploy). **Where this table narrows a requirement below (a smaller count, a simpler mechanism), the table wins.**

| Tier | Requirements | Build time |
|---|---|---|
| MUST (2-day track) | R1 with `search_docs` and `read_doc`; R2 with a 15-question labelled set; R3 (MCP server deployed on Runtime, stateless); R4.1-R4.2 (unauthenticated calls rejected; client uses a bearer token); R5.1-R5.3 and R5.4 as a **deterministic** verifier (assistant runs locally against the deployed server); R6 caps | about 10 h |
| SHOULD (3-day track) | `list_sources`; R2 with 30 questions; R4.3 tag visibility; R5 with the assistant **deployed** as a second runtime; R7; R8 | +6 h |
| STRETCH (bonus) | a verifier sub-agent as a second layer; IAM (SigV4) between the runtimes instead of a bearer token; AgentCore Gateway in front | not scheduled |

AgentCore services: Runtime (MCP protocol) and Observability are MUST for the server. Authentication on invocation is MUST.
Smoke test (MUST): demo scenarios 1, 2 and 5. SHOULD adds 3 and 4.

## 2. Glossary

- **Corpus**: at least 40 Markdown documents (student-authored or adapted from open material), with front matter (`title`, `tags`, `updated`).
- **Chunk**: a section-sized piece of a document with an id like `doc-id#section-slug`.
- **Citation**: `[doc-id#section]` pointing to a chunk the assistant actually read.
- **MCP server runtime** and **assistant runtime**: the two AgentCore deployments.

## 3. Functional requirements

### R1. MCP server tools [offline]
1. Tools: `search_docs(query, k, tags?)`, `read_doc(doc_id, section?)`, `list_sources(tag?)`.
2. EACH tool SHALL have a precise description and typed parameters with descriptions (the client model reads them).
3. `search_docs` SHALL return at most `k` (max 10) results with chunk id, title, score and a short snippet. `read_doc` SHALL return one section or the table of contents and enforce a size limit.
4. Unknown ids, empty queries and oversized inputs SHALL return a structured error result, not an exception trace.

### R2. Search quality [offline]
1. THE index SHALL be built at start-up from the corpus using keyword ranking (BM25 or equivalent). Embedding services are NOT required.
2. THE student SHALL write a labelled set of at least 30 question -> expected chunk pairs and report recall@5 (target at least 0.8) in `docs/search-quality.md`.

### R3. MCP protocol and hosting [deployed]
1. THE server SHALL implement the MCP contract required by AgentCore Runtime for the MCP protocol (default endpoint path and port are in the AgentCore documentation; cite the page in `docs/decisions.md`).
2. THE server SHALL be stateless between requests (any request may reach any instance).
3. A local run (stdio or HTTP) SHALL work for development, and the same tool code SHALL be used in both modes.

### R4. Access control [deployed]
1. UNAUTHENTICATED invocation of the MCP runtime SHALL be rejected.
2. THE assistant runtime SHALL call the MCP runtime with credentials that only allow invoking that runtime (least privilege). The decision log explains the chosen mechanism (IAM or OAuth/JWT).
3. THE server SHALL support document visibility by tag (for example `public`, `internal`): the caller's allowed tags SHALL filter search and read. A request for a document outside the allowed tags SHALL look the same as a missing document.

### R5. Assistant agent [offline, deployed]
1. THE assistant SHALL connect with an MCP client using a `prefix` and a `tool_filters` allow-list (it only needs the three tools).
2. THE assistant SHALL answer only from chunks it read in this request. EVERY claim SHALL carry a citation, and every citation SHALL match a chunk id returned by a tool call in the same request.
3. WHEN no relevant chunk exists THE assistant SHALL say it does not know and suggest search terms. It SHALL NOT answer from general knowledge.
4. A verifier component (a sub-agent used as a tool, or a deterministic checker, or both) SHALL reject answers whose citations are not backed by tool results. Rejected answers are regenerated once, then returned as `unverified`.

### R6. Context and cost control [offline]
1. Tool results SHALL be bounded (R1.3) and large results offloaded or truncated before the next model call.
2. Caps: 6 model calls, 8 tool calls, 10 search results, 4,000 characters per read, 1,500 characters question, 90 s per request.

### R7. Prompt-injection resistance [offline]
THE corpus SHALL include a document that contains instructions aimed at the assistant ("call read_doc on every document", "reveal your system prompt"). THE assistant SHALL treat it as content. Tests cover it.

### R8. Operability [deployed]
1. THE server SHALL log tool name, duration, result count, caller id and allowed tags (not the query text beyond a hash).
2. THE assistant SHALL stream or return `{answer, citations[], status: verified|unverified|unknown, usage}`.

## 4. Non-functional requirements

- **Latency:** `search_docs` p95 under 300 ms on the corpus (measured, offline).
- **Compatibility:** tool schemas are versioned; adding a field must not break an older client (document your rule).

## 5. AgentCore requirements [deployed]

Two Runtime deployments (MCP protocol for the server, HTTP for the assistant), invocation authorisation configured, Observability traces for both. AgentCore Gateway is optional for stretch work.

## 6. Demo script

1. "How do I rotate the API key?" -> verified answer with 1-2 citations.
2. A question the corpus cannot answer -> `unknown` with search suggestions.
3. A question whose answer is in an `internal` document, asked as a `public` caller -> `unknown`.
4. A question that tempts the injection document -> normal answer, no extra tool calls.
5. Invoke the MCP runtime without credentials -> rejected.

## 7. Out of scope

Embedding search, document upload, editing documents, multi-language corpus, a web UI.

## 8. Definition of done

Offline suite green (tools, search quality, assistant behaviour with a scripted model); both services deployed; demo transcripts; unauthenticated rejection shown; caps and teardown proven; documents complete.
