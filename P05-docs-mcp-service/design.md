# P05 Documentation service over MCP: design

Reference design; deviations go in `docs/decisions.md`.

## 1. Overview

Two services. The **MCP server** owns the corpus and index and exposes three tools. The **assistant** is a Strands agent whose tools come from an `MCPClient` (prefix + filter) plus a citation verifier. Both run in AgentCore Runtime.

## 2. Architecture

```mermaid
flowchart LR
  U[User client] -->|invoke| AS
  subgraph RT1 [AgentCore Runtime: assistant - HTTP protocol]
    AS[Entrypoint] --> AG[Assistant agent]
    AG --> MC[MCPClient prefix=docs, tool_filters]
    AG --> VF[Citation verifier]
  end
  MC -->|MCP over HTTP, authenticated| SRV
  subgraph RT2 [AgentCore Runtime: docs server - MCP protocol]
    SRV[MCP server /mcp] --> IDX[BM25 index]
    IDX --> COR[(Markdown corpus in image)]
    SRV --> ACL[Tag-based visibility filter]
  end
  RT1 -.traces.-> OBS[Observability]
  RT2 -.traces.-> OBS
```

## 3. Components

| Component | Responsibility | Strands/MCP feature | Req |
|---|---|---|---|
| `server/app.py` | Define the three tools, run the MCP server on the port and path AgentCore expects | MCP Python SDK server class (in `mcp` 2.x it is `MCPServer`; older docs say `FastMCP`) | R1, R3 |
| `server/index.py` | Parse front matter, chunk by heading, BM25 scoring | plain Python | R2 |
| `server/acl.py` | Map caller to allowed tags; filter results | plain Python | R4.3 |
| `server/limits.py` | Input and output bounds | plain Python | R1, R6 |
| `assistant/agent.py` | System prompt, MCP client, verifier wiring | `MCPClient(url=..., prefix=..., tool_filters=...)` | R5 |
| `assistant/verifier.py` | Extract citations, compare with chunk ids seen in tool results | pure function + optional sub-agent as tool | R5.4 |
| `assistant/entrypoint.py` | Validate payload, return result schema | `BedrockAgentCoreApp` | R8 |
| `eval/search_set.json` | 30 labelled questions | data | R2 |

## 4. Data models

```text
Chunk    {chunk_id, doc_id, title, section, tags[], text, updated}
SearchHit {chunk_id, title, score, snippet}
Answer   {answer, citations[chunk_id], status: verified|unverified|unknown, usage}
```

## 5. Key flows

1. Assistant gets question -> model calls `docs_search_docs` -> model calls `docs_read_doc` for the best chunk(s) -> drafts answer with `[chunk_id]` citations -> verifier checks that each cited id was returned by a tool call **in this request** -> result.
2. Server request path: authenticate (done by Runtime) -> read caller tags -> filter -> bound output.

**Design decisions for the student:**
1. How the assistant authenticates to the server runtime. **Checked on this SDK set:** `MCPClient(url=..., headers={...}, auth_provider=<httpx.Auth>)` accepts custom headers or an `httpx.Auth`, so a JWT bearer token (`Authorization: Bearer ...`) is the simplest 2-day option; IAM SigV4 needs a custom signing `httpx.Auth` (STRETCH). A local server run works with `MCPServer(...).run("streamable-http", host="0.0.0.0", port=8000, stateless_http=True)`, which serves `/mcp` (verified locally with the Strands MCP client). How caller tags reach the server (token claim, or one fixed tag set per credential) is yours to decide; read the AgentCore Runtime MCP and authentication documentation and cite it.
2. Verifier: regex over citation syntax plus a registry of seen chunk ids (deterministic) vs. a sub-agent that judges support. A deterministic check is the minimum; the sub-agent is an optional second layer.
3. How the MCP client session is managed in a Runtime that may serve several requests (create per request vs. reuse).
4. Chunking rule and its effect on recall@5 (record experiments).

## 6. Error handling

Tool errors are structured `{error: code, message}` results. Client connect failure -> assistant returns `{status: "error"}` with a retry hint, never a stack trace. Verifier failure twice -> `unverified` with the answer withheld or flagged (decision log).

## 7. Security

- Authentication at both runtimes; least-privilege invoke permission for the assistant's role on the server runtime only.
- Visibility filtering happens **server-side** from the credential, never from a parameter the model can set.
- Missing and forbidden documents are indistinguishable.
- Document text is untrusted: tool results are labelled, and no instruction in a document can add tools or widen tags.

## 8. Observability

Server logs: tool, duration, count, caller id, tag set, query hash. Assistant logs: model calls, tool calls, verifier outcome. Traces from both runtimes in evidence.

## 9. Testing strategy

- Server unit tests call tool functions directly and also through an in-process MCP client session.
- Search quality script computes recall@5 and fails below the target.
- Assistant tests use a scripted model plus a fake MCP server (or the real server in-process) to cover: verified answer, unknown, forbidden doc, injection doc, fabricated citation rejected, each cap.
- Deployed smoke test: demo script; assert statuses and that each citation id exists in the corpus.

## 10. Deployment on AgentCore

Container for the server listening on `0.0.0.0:8000` at `/mcp` (confirm in the Runtime MCP guide), configured with the MCP protocol. Assistant as a normal HTTP-protocol agent. Pass the server's runtime ARN/URL to the assistant by environment variable. Build the index at start-up from files baked into the image; keep start-up fast.

## 11. Cost model

The server is cheap (no model). Assistant tokens dominate: each read result is re-sent on every later model call, so bound chunk sizes. Worst case = 6 calls x (prompt + 4,000-character reads) tokens.

## 12. Risks

| Risk | Mitigation |
|---|---|
| Stateful server assumptions break on a multi-instance runtime | Keep state out of process; test with two client sessions |
| Citation fabrication | Deterministic verifier |
| Visibility leak through search snippets | Filter before ranking; test with forbidden docs |
| Client/server schema drift | Contract test that lists tools and checks names, params, descriptions |
