# Decision log: P05-docs-mcp-service

This log consolidates the project's architectural choices (`ADR-001` through `ADR-005`), build-phase design choices, and the tool schema compatibility rule.

## D1. Inter-runtime authentication and server-side tag visibility (`ADR-001`)
- Date: 2026-12-17
- Context / question: How should the assistant runtime authenticate to the MCP server runtime and pass document visibility tags?
- Options considered:
  1. JWT bearer token (`Authorization: Bearer <JWT>`) with `allowed_tags` claim verified server-side.
  2. IAM SigV4 custom `httpx.Auth` signer (STRETCH B2).
- Decision and reason: Option 1 (`JWT bearer token`). Supported directly by `MCPClient(url=..., headers=...)` in `strands-agents` and `MCPServer(token_verifier=..., auth=...)` in `mcp` 2.3.0. Allowed tags (`allowed_tags` claim) are read strictly server-side in `server/acl.py`, defaulting to `public` if unauthenticated in local stdio/dev mode and rejecting unauthenticated HTTP requests with HTTP 401 when `MCP_REQUIRE_AUTH=true`.
- Consequences / what could go wrong: Token issuer setup (for example Cognito) and token lifetime remain deploy-phase items (`docs/deploy.md`).
- Evidence (test, trace, measurement): `tests/test_mcp_server.py::test_stateless_http_server_concurrent_strands_sessions`, `tests/test_acl_and_logging.py`.

## D2. Model and region configuration (`ADR-005`)
- Date: 2026-12-17
- Context / question: Which model family and AWS region should the assistant use, and how should they be configured?
- Options considered:
  1. Hard-code defaults in Python config.
  2. Read `MODEL_ID` and `AWS_REGION` strictly from environment variables (`common/config.py`).
- Decision and reason: Option 2 (Claude Haiku family in `ap-south-1` configured strictly via `MODEL_ID` and `AWS_REGION` env vars). Prevents accidental hard-coding (scoring rule X1) and lets offline tests run with `ScriptedModel` and zero AWS credentials.
- Consequences / what could go wrong: Model ID availability and inference profile requirements in `ap-south-1` must be verified with valid AWS credentials before first deployment.
- Evidence (test, trace, measurement): `tests/test_config_and_logging.py::test_no_hardcoded_model_id_or_region_in_source`, `scripts/check_secrets.py`.

## D3. Deterministic citation verifier and `unverified` handling (`ADR-002`)
- Date: 2026-12-17
- Context / question: How should citations be verified, and should an answer that fails verification twice be withheld or flagged?
- Options considered:
  1. Deterministic pure-function regex + per-request `SeenChunkRegistry` populated only by `read_doc` results; flag failed answers with `[UNVERIFIED: ...]` and `status: "unverified"`.
  2. Additional verifier sub-agent (STRETCH B1).
- Decision and reason: Option 1. Deterministic verification adds zero model calls or latency, reliably catches fabricated or unread citations, and only counts chunks read via `read_doc` (`mode == "section"`). When regeneration once still fails, the response is returned with `status: "unverified"` and an explicit `[UNVERIFIED: ...]` banner (never returned as `verified`).
- Consequences / what could go wrong: Does not judge semantic entailment of real-but-off-topic citations.
- Evidence (test, trace, measurement): `tests/test_verifier.py`, `tests/test_assistant.py`.

## D4. Per-request MCP client session (`ADR-003`)
- Date: 2026-12-17
- Context / question: Should the assistant open one `MCPClient` per request or share one session across requests?
- Options considered:
  1. New `MCPClient` opened and closed inside each `answer_question` invocation.
  2. Long-lived shared `MCPClient`.
- Decision and reason: Option 1. Guarantees per-caller bearer tokens and visibility scopes cannot leak across requests, and pairs cleanly with a stateless `/mcp` server (`stateless_http=True`).
- Consequences / what could go wrong: Small connection setup overhead per request counted against the 90 s cap.
- Evidence (test, trace, measurement): `tests/test_mcp_server.py::test_stateless_http_server_concurrent_strands_sessions`, `tests/test_assistant.py`.

## D5. Heading-section chunking (`ADR-004`)
- Date: 2026-12-17
- Context / question: How should Markdown documents be chunked for BM25 indexing?
- Options considered:
  1. One chunk per ATX heading section (`doc-id#section-slug`).
  2. Split sections over ~1,000 characters into sub-chunks.
- Decision and reason: Option 1 (`heading_section`) in `server/index.py`, boosting title and heading tokens lightly in BM25 (`k1=1.5`, `b=0.75`). Achieved `recall@5 = 1.0` (30/30) and `p95 = 0.300 ms` on `eval/search_set.json`.
- Consequences / what could go wrong: Very long sections are truncated to `MAX_READ_CHARS` (4,000 chars) on `read_doc`.
- Evidence (test, trace, measurement): `docs/search-quality.md`, `tests/test_search_quality.py`.

## D6. Tool schema compatibility rule and shared `common/` package
- Date: 2026-12-18
- Context / question: How do we prevent MCP tool schema drift across clients, and where does shared config/logging live relative to `design.md`?
- Options considered:
  1. Unversioned tool payloads; duplicate config/logging across `server/` and `assistant/`.
  2. Versioned payloads (`schema_version = "1.0.0"`) with an additive-only rule, plus a `common/` package for config and JSON logging.
- Decision and reason: Option 2.
  - **Schema compatibility rule (NFR-2)**: Every structured MCP tool response includes `schema_version` (`"1.0.0"`). Adding optional parameters with defaults or new response fields is backward-compatible within `1.x`. Removing/renaming tools or parameters, or changing existing required parameter types, requires bumping the major version and updating contract tests.
  - **Layout note vs `design.md`**: Added `common/config.py` and `common/logging_utils.py` alongside the modules in `design.md` so both `server/` and `assistant/` share identical hard caps (`MAX_MODEL_CALLS=6`, `MAX_TOOL_CALLS=8`, `MAX_SEARCH_RESULTS=10`, `MAX_READ_CHARS=4000`, `MAX_QUESTION_CHARS=1500`, `MAX_REQUEST_SECONDS=90`) and JSON log redaction without duplicating code.
- Consequences / what could go wrong: Container Dockerfiles must copy `common/` into both images.
- Evidence (test, trace, measurement): `tests/test_mcp_server.py::test_mcp_tool_contract_and_in_process_http_session`, `tests/test_config_and_logging.py`.

## D7. Reused code (C10)
- Modules copied from earlier projects: None. All application modules (`common/`, `server/`, `assistant/`, `corpus/`, `eval/`, `scripts/`, `tests/`) were authored fresh for `P05-docs-mcp-service`.

## D8. Built-in browser UI route on `assistant/entrypoint.py` (`GET /`)
- Date: 2026-12-18
- Context / question: Although a web UI is out of scope in `requirements.md`, the user requested a simple frontend page served directly from the assistant runtime.
- Options considered:
  1. Separate local dev server (`scripts/local_ui.py`).
  2. Serve a static single-file HTML interface (`assistant/ui.html`) on `GET /` inside `BedrockAgentCoreApp` while keeping `POST /invocations` and `GET /ping` intact.
- Decision and reason: Option 2 (`assistant/ui.html` served at `GET /` via `app.add_route`). Uses zero external CDN scripts, renders model output strictly with `textContent` to avoid XSS, enforces the 1,500-char limit in the form, and adds no extra runtime processes or dependencies while keeping `assistant/entrypoint.py` API contracts unchanged.
- Consequences / what could go wrong: Adds `assistant/ui.html` and one read-only `GET /` route beyond `design.md`; `Dockerfile.assistant` already copies `assistant/` so the page is packaged automatically.
- Evidence (test, trace, measurement): `tests/test_entrypoint.py::test_agentcore_http_invocations_and_ping_endpoints`.

