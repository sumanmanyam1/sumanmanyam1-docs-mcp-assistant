# AI notes: P05-docs-mcp-service

Notes on real bugs and SDK mismatches caught during offline implementation and testing.

| # | What happened or was initially written | Why it was wrong or risky | How it was noticed (test, review, run) | What was changed |
|---|---|---|---|---|
| 1 | Tool parameter descriptions placed only in function docstrings on `MCPServer` tools | `mcp` 2.3.0 `MCPServer` generates JSON schema from Pydantic `Annotated[..., Field(description=...)]`, so docstring `Args:` left `input_schema["properties"][param]` without a `"description"` field (failing R1.2). | Contract test `tests/test_mcp_server.py::test_mcp_tool_contract_and_in_process_http_session` asserted `schema.get("description")` and failed on `search_docs.query`. | Updated `server/app.py` parameters to use `Annotated[T, Field(description=...)]`. |
| 2 | Passing `tools=[mcp_client]` into `Agent(...)` inside a `with mcp_client:` context block | `strands-agents` `1.70.0` calls `mcp_client.start()` automatically inside `Agent.load_tools()`, raising `MCPClientInitializationError: the client session is currently running`. | Offline `tests/test_assistant.py` failed immediately when starting the assistant against the local HTTP MCP server. | Kept the explicit per-request `with mcp_client:` lifecycle (ADR-003) and passed `tools=list(mcp_client.list_tools_sync())` into `Agent(...)`. |
| 3 | Checking timeout only inside `BeforeModelCallEvent` when a test clock crossed 90 s right before the regeneration branch | If the first turn finished before 90 s and failed citation verification, and the clock crossed 90 s before regeneration, skipping the retry left `cap_hit=None` instead of recording `"request_timeout"`. | `tests/test_assistant.py::test_assistant_enforces_all_r6_caps_and_connection_error` asserted `cap_hit == "request_timeout"`. | Explicitly set `hooks.cap_hit = hooks.cap_hit or "request_timeout"` in `assistant/agent.py` when elapsed time hits `max_request_seconds` before retry, and tested pre-model-call timeout cancellation directly. |

## Practices that helped most
- Writing contract tests against the live `mcp` 2.3.0 `ClientSession` and Strands `MCPClient` over real localhost HTTP rather than mocking away protocol serialization.
- Enforcing `ScriptedModel(Model)` offline tests so every cap and verification path runs deterministically without AWS credentials.
