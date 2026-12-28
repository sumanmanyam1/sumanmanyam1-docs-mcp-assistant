# Build Readiness: P05-docs-mcp-service

**Decisions completed**: 5 (ADR-001 to ADR-005)
**Decisions deferred**: token issuer, tag-claim name and token lifetime, handling of `unverified` answers (withheld or flagged)

## Architecture at a Glance
- **Compute**: two AgentCore Runtime deployments. The MCP server uses the MCP protocol. The assistant uses HTTP.
- **Data**: Markdown corpus (40+ docs) baked into the server image. BM25 index built at start-up. No database.
- **API**: MCP tools `search_docs`, `read_doc`, `list_sources` at `/mcp` on port 8000 (confirm in the AgentCore MCP guide).
- **Deployment**: container images on AgentCore Runtime in ap-south-1. Account map not yet recorded.
- **Agent orchestration**: single Strands agent with an `MCPClient` (prefix `docs`, tool_filters) and a deterministic verifier.

## Build Constraints (from decisions)
- JWT bearer auth. Tags come from a token claim, read server-side only (ADR-001).
- Verifier is a pure function over a per-request registry of chunk ids. Regenerate once, then `unverified` (ADR-002).
- New MCP session per request (ADR-003).
- Chunk by heading section with ids `doc-id#section-slug`. Reopen if recall@5 < 0.8 (ADR-004).
- Model id and region come from environment, never hard-coded (ADR-005).
- Caps: 6 model calls, 8 tool calls, 10 search results, 4,000 chars per read, 1,500 chars question, 90 s per request. Each needs an offline test.
- The offline test suite must run with no AWS credentials.

## Known Risks Entering Build
- Haiku availability in ap-south-1 is unverified. Local AWS credentials are currently invalid.
- No `cloud_account_map` in context.json. The deploy gate will hard-stop until one is recorded.
- Token issuer is undecided. It blocks the deployed auth path, not the offline build.
- The verifier does not check that a real citation supports its claim.

## Recommended Build Order
1. Walking skeleton: `server/index.py` (front matter, chunking, BM25) with 10 or more sample docs, plus `search_docs` and `read_doc` tested offline. Start the labelled set `eval/search_set.json`.
2. `limits.py`, structured errors, `acl.py`, `list_sources`, and the full 40-doc corpus with the injection doc.
3. `assistant/verifier.py`, then `agent.py` with a scripted model, then `entrypoint.py`.
4. Deploy: budget, cost estimate, then the live-target confirmation gate.
