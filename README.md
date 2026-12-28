# P05 Documentation Service over MCP

Two-service internal documentation Q&A system built for AWS Bedrock AgentCore Runtime:
1. **MCP Docs Server (`server/`)**: Indexes 42 Markdown documents (`corpus/`) by heading section (`doc-id#section-slug`), ranks results with pure-Python BM25, enforces input/output limits and tag-based visibility ACLs (`server/acl.py`), and exposes `search_docs`, `read_doc`, and `list_sources` over stateless Streamable HTTP (`/mcp`) and `stdio`.
2. **Documentation Assistant (`assistant/`)**: Strands agent connecting via per-request `MCPClient` (`prefix="docs"`, strict `tool_filters`), enforcing all hard caps (`6` model calls, `8` tool calls, `10` search results, `4,000` chars per read, `1,500` chars per question, `90 s` timeout), verifying every `[doc-id#section]` citation deterministically (`assistant/verifier.py`), and serving `/invocations` + `/ping` via `BedrockAgentCoreApp` (`assistant/entrypoint.py`).

## Repository Layout

- `common/`: Environment config (`MODEL_ID`, `AWS_REGION`, hard caps) and structured JSON logging (`common/logging_utils.py`).
- `server/`: `app.py` (MCP server), `index.py` (BM25 + heading chunker), `acl.py` (JWT & tag ACLs), `limits.py` (bounds & `{error, message}` errors).
- `assistant/`: `agent.py` (Strands agent + guardrail hooks), `verifier.py` (deterministic citation check), `entrypoint.py` (`BedrockAgentCoreApp` with `/invocations`, `/ping`, and `GET /` web UI), `ui.html` (frontend page).
- `corpus/`: 42 Markdown documents (`public` and `internal` visibility tags, plus prompt-injection test doc `vendor-webhook-faq.md`).
- `eval/`: `search_set.json` (30 labelled query-to-chunk evaluation pairs).
- `scripts/`: `eval_search.py` (recall@5 & p95 latency benchmark) and `check_secrets.py`.
- `tests/`: Offline `pytest` suite runnable with zero AWS credentials.
- `docs/`: `decisions.md`, `search-quality.md`, `deploy.md`, `cost-estimate.md`, `ai-notes.md`, and `decisions/` ADRs.

## Offline Verification (No AWS Credentials Required)

```bash
env -u AWS_ACCESS_KEY_ID -u AWS_SECRET_ACCESS_KEY -u AWS_SESSION_TOKEN -u AWS_PROFILE \
  .venv/bin/pytest
.venv/bin/python scripts/eval_search.py
.venv/bin/python scripts/check_secrets.py
```

See [docs/deploy.md](docs/deploy.md) for local HTTP server instructions, Docker builds, and pre-deploy AWS steps.
