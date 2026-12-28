"""Tests for Tasks 2, 6 & 7: MCP tool contract, in-process MCP session, HTTP statelessness, and auth rejection."""

from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx2
import jwt
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from strands.tools.mcp import MCPClient

from common.config import ServerConfig
from server.app import create_http_app, create_mcp_server
from server.index import DocsIndex


def _build_corpus(tmp_path: Path) -> Path:
    (tmp_path / "api-key-rotation.md").write_text(
        """---
title: API Key Rotation Guide
tags: [public]
updated: 2026-10-01
---
## Rotate Steps

Use the rotate-key command to issue a new API key and revoke the previous one.
""",
        encoding="utf-8",
    )
    (tmp_path / "secret-runbook.md").write_text(
        """---
title: Internal Secret Runbook
tags: [internal]
updated: 2026-10-02
---
## Vault Root Token

Only internal security admins can read the vault root token rotation schedule.
""",
        encoding="utf-8",
    )
    return tmp_path


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _run_http_server(app, port: int):
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 5.0
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    return server, thread


def test_mcp_tool_contract_and_in_process_http_session(tmp_path: Path) -> None:
    corpus = _build_corpus(tmp_path)
    cfg = ServerConfig(
        corpus_dir=corpus,
        host="127.0.0.1",
        port=8000,
        mcp_path="/mcp",
        require_auth=False,
        jwt_secret=None,
        jwt_public_key=None,
        jwt_issuer=None,
        jwt_audience=None,
        jwt_algorithms=("HS256",),
        tag_claim="allowed_tags",
        default_public_tags=("public",),
        log_level="INFO",
    )
    app = create_http_app(config=cfg, index=DocsIndex.from_directory(corpus))

    async def _exercise() -> None:
        async with app.router.lifespan_context(app):
            transport = httpx2.ASGITransport(app=app)
            async with httpx2.AsyncClient(
                transport=transport, base_url="http://127.0.0.1:8000"
            ) as http_client:
                async with streamable_http_client(
                    "http://127.0.0.1:8000/mcp", http_client=http_client
                ) as (read_stream, write_stream):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.discover()
                        tools_res = await session.list_tools()
                        by_name = {t.name: t for t in tools_res.tools}
                        assert set(by_name) == {"search_docs", "read_doc", "list_sources"}

                        # Contract assertions: descriptions and parameter schemas exist
                        for name, tool in by_name.items():
                            assert tool.description and len(tool.description.strip()) > 20, name
                            props = tool.input_schema.get("properties", {})
                            assert isinstance(props, dict)
                            for param_name, schema in props.items():
                                assert schema.get("description"), f"{name}.{param_name} missing description"

                        assert set(by_name["search_docs"].input_schema["properties"]) == {
                            "query",
                            "k",
                            "tags",
                        }
                        assert set(by_name["read_doc"].input_schema["properties"]) == {
                            "doc_id",
                            "section",
                        }
                        assert set(by_name["list_sources"].input_schema["properties"]) == {
                            "tag",
                        }

                        call_res = await session.call_tool(
                            "search_docs", {"query": "rotate API key", "k": 3}
                        )
                        payload = json.loads(call_res.content[0].text)
                        assert payload["results"][0]["chunk_id"] == "api-key-rotation#rotate-steps"

    asyncio.run(_exercise())


def test_stateless_http_server_concurrent_strands_sessions(tmp_path: Path) -> None:
    corpus = _build_corpus(tmp_path)
    port = _free_port()
    secret = "unit-test-signing-key-32bytes-min"
    cfg = ServerConfig(
        corpus_dir=corpus,
        host="127.0.0.1",
        port=port,
        mcp_path="/mcp",
        require_auth=True,
        jwt_secret=secret,
        jwt_public_key=None,
        jwt_issuer="https://auth.local",
        jwt_audience="docs-mcp",
        jwt_algorithms=("HS256",),
        tag_claim="allowed_tags",
        default_public_tags=("public",),
        log_level="INFO",
    )
    app = create_http_app(config=cfg, index=DocsIndex.from_directory(corpus))
    server, thread = _run_http_server(app, port)
    try:
        exp = datetime.now(timezone.utc) + timedelta(minutes=10)
        public_tok = jwt.encode(
            {
                "sub": "public-caller",
                "iss": "https://auth.local",
                "aud": "docs-mcp",
                "allowed_tags": ["public"],
                "exp": exp,
            },
            secret,
            algorithm="HS256",
        )
        internal_tok = jwt.encode(
            {
                "sub": "internal-caller",
                "iss": "https://auth.local",
                "aud": "docs-mcp",
                "allowed_tags": ["public", "internal"],
                "exp": exp,
            },
            secret,
            algorithm="HS256",
        )

        # Unauthenticated call must be rejected (401)
        unauth_resp = httpx2.post(
            f"http://127.0.0.1:{port}/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert unauth_resp.status_code == 401

        # Two concurrent Strands MCPClient sessions see independent visibility
        c1 = MCPClient(
            url=f"http://127.0.0.1:{port}/mcp",
            headers={"Authorization": f"Bearer {public_tok}"},
            prefix="docs",
            tool_filters={"allowed": ["search_docs", "read_doc", "list_sources"]},
        )
        c2 = MCPClient(
            url=f"http://127.0.0.1:{port}/mcp",
            headers={"Authorization": f"Bearer {internal_tok}"},
            prefix="docs",
            tool_filters={"allowed": ["search_docs", "read_doc", "list_sources"]},
        )
        with c1, c2:
            tools1 = {t.tool_name for t in c1.list_tools_sync()}
            assert tools1 == {"docs_search_docs", "docs_read_doc", "docs_list_sources"}

            pub_res = c1.call_tool_sync(
                "call-1", "list_sources", arguments={}
            )
            int_res = c2.call_tool_sync(
                "call-2", "list_sources", arguments={}
            )
            pub_json = json.loads(pub_res["content"][0]["text"])
            int_json = json.loads(int_res["content"][0]["text"])
            assert [s["doc_id"] for s in pub_json["sources"]] == ["api-key-rotation"]
            assert [s["doc_id"] for s in int_json["sources"]] == [
                "api-key-rotation",
                "secret-runbook",
            ]
    finally:
        server.should_exit = True
        thread.join(timeout=5)
