"""Test Task 2 / R3.3: MCP server works over stdio transport using the same tool code."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_mcp_server_stdio_transport() -> None:
    async def _run() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "server.app", "--transport", "stdio"],
            cwd=str(PROJECT_ROOT),
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.discover()
                tools_res = await session.list_tools()
                names = {t.name for t in tools_res.tools}
                assert names == {"search_docs", "read_doc", "list_sources"}

                res = await session.call_tool(
                    "search_docs", {"query": "rotate API key", "k": 3}
                )
                payload = json.loads(res.content[0].text)
                assert payload["results"][0]["doc_id"] == "api-key-rotation"

    asyncio.run(_run())
