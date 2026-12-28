"""Stateless MCP documentation server exposing search_docs, read_doc, and list_sources."""

from __future__ import annotations

import argparse
import time
from typing import Annotated, Any

from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl, Field

from common.config import MAX_READ_CHARS, SCHEMA_VERSION, ServerConfig
from common.logging_utils import configure_json_logging, hash_text
from server.acl import CallerContext, JwtTokenVerifier, resolve_caller_context
from server.index import DocsIndex
from server.limits import (
    error_result,
    truncate_text,
    validate_list_tag,
    validate_read_inputs,
    validate_search_inputs,
)


def _log_tool_call(
    logger: Any,
    *,
    tool_name: str,
    started_at: float,
    result_count: int,
    caller: CallerContext,
    query_hash: str | None = None,
    status: str = "ok",
) -> None:
    duration_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
    extra: dict[str, Any] = {
        "tool_name": tool_name,
        "duration_ms": duration_ms,
        "result_count": result_count,
        "caller_id": caller.caller_id,
        "allowed_tags": sorted(caller.allowed_tags),
        "status": status,
    }
    if query_hash is not None:
        extra["query_hash"] = query_hash
    logger.info("mcp_tool_call", extra=extra)


def tool_search_docs(
    index: DocsIndex,
    config: ServerConfig,
    logger: Any,
    *,
    query: str,
    k: int = 5,
    tags: list[str] | None = None,
    caller: CallerContext | None = None,
    headers: Any = None,
) -> dict[str, Any]:
    """Core implementation of search_docs shared by HTTP, stdio, and unit tests."""
    started = time.perf_counter()
    resolved_caller = resolve_caller_context(config, headers=headers, explicit_caller=caller)
    query_hash = hash_text(query) if isinstance(query, str) else hash_text("")

    validated = validate_search_inputs(query, k, tags)
    if isinstance(validated, dict):
        _log_tool_call(
            logger,
            tool_name="search_docs",
            started_at=started,
            result_count=0,
            caller=resolved_caller,
            query_hash=query_hash,
            status=validated["error"],
        )
        return validated

    cleaned_query, bounded_k, tag_filter = validated
    hits = index.search(
        cleaned_query,
        k=bounded_k,
        allowed_tags=set(resolved_caller.allowed_tags),
        tag_filter=tag_filter,
    )
    results = [
        {
            "chunk_id": hit.chunk_id,
            "doc_id": hit.doc_id,
            "title": hit.title,
            "section": hit.section,
            "score": hit.score,
            "snippet": hit.snippet,
        }
        for hit in hits
    ]
    _log_tool_call(
        logger,
        tool_name="search_docs",
        started_at=started,
        result_count=len(results),
        caller=resolved_caller,
        query_hash=query_hash,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "results": results,
        "total": len(results),
    }


def tool_read_doc(
    index: DocsIndex,
    config: ServerConfig,
    logger: Any,
    *,
    doc_id: str,
    section: str | None = None,
    caller: CallerContext | None = None,
    headers: Any = None,
) -> dict[str, Any]:
    """Core implementation of read_doc shared by HTTP, stdio, and unit tests."""
    started = time.perf_counter()
    resolved_caller = resolve_caller_context(config, headers=headers, explicit_caller=caller)

    validated = validate_read_inputs(doc_id, section)
    if isinstance(validated, dict):
        _log_tool_call(
            logger,
            tool_name="read_doc",
            started_at=started,
            result_count=0,
            caller=resolved_caller,
            status=validated["error"],
        )
        return validated

    cleaned_doc, cleaned_section = validated
    allowed = set(resolved_caller.allowed_tags)
    doc = index.get_document(cleaned_doc, allowed_tags=allowed)
    if doc is None:
        _log_tool_call(
            logger,
            tool_name="read_doc",
            started_at=started,
            result_count=0,
            caller=resolved_caller,
            status="not_found",
        )
        return error_result("not_found", f"Document '{cleaned_doc}' was not found")

    if cleaned_section is None:
        toc = [
            {
                "chunk_id": chunk.chunk_id,
                "section": chunk.section,
                "heading": chunk.heading,
                "level": chunk.level,
                "char_count": len(chunk.text),
            }
            for chunk in doc.chunks
        ]
        _log_tool_call(
            logger,
            tool_name="read_doc",
            started_at=started,
            result_count=len(toc),
            caller=resolved_caller,
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "mode": "toc",
            "doc_id": doc.doc_id,
            "title": doc.title,
            "tags": list(doc.tags),
            "updated": doc.updated,
            "sections": toc,
        }

    chunk = index.get_chunk(cleaned_doc, cleaned_section, allowed_tags=allowed)
    if chunk is None:
        _log_tool_call(
            logger,
            tool_name="read_doc",
            started_at=started,
            result_count=0,
            caller=resolved_caller,
            status="not_found",
        )
        return error_result(
            "not_found",
            f"Section '{cleaned_section}' in document '{cleaned_doc}' was not found",
        )

    bounded_text, truncated = truncate_text(chunk.text, MAX_READ_CHARS)
    _log_tool_call(
        logger,
        tool_name="read_doc",
        started_at=started,
        result_count=1,
        caller=resolved_caller,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "section",
        "chunk_id": chunk.chunk_id,
        "doc_id": chunk.doc_id,
        "title": chunk.title,
        "section": chunk.section,
        "heading": chunk.heading,
        "tags": list(chunk.tags),
        "updated": chunk.updated,
        "text": bounded_text,
        "truncated": truncated,
    }


def tool_list_sources(
    index: DocsIndex,
    config: ServerConfig,
    logger: Any,
    *,
    tag: str | None = None,
    caller: CallerContext | None = None,
    headers: Any = None,
) -> dict[str, Any]:
    """Core implementation of list_sources shared by HTTP, stdio, and unit tests."""
    started = time.perf_counter()
    resolved_caller = resolve_caller_context(config, headers=headers, explicit_caller=caller)

    validated = validate_list_tag(tag)
    if isinstance(validated, dict):
        _log_tool_call(
            logger,
            tool_name="list_sources",
            started_at=started,
            result_count=0,
            caller=resolved_caller,
            status=validated["error"],
        )
        return validated

    docs = index.list_documents(
        allowed_tags=set(resolved_caller.allowed_tags),
        tag_filter=validated,
    )
    sources = [
        {
            "doc_id": doc.doc_id,
            "title": doc.title,
            "tags": list(doc.tags),
            "updated": doc.updated,
            "section_count": len(doc.chunks),
        }
        for doc in docs
    ]
    _log_tool_call(
        logger,
        tool_name="list_sources",
        started_at=started,
        result_count=len(sources),
        caller=resolved_caller,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "sources": sources,
        "total": len(sources),
    }


def create_mcp_server(
    config: ServerConfig | None = None,
    index: DocsIndex | None = None,
) -> tuple[MCPServer, DocsIndex, ServerConfig]:
    """Build a stateless MCPServer instance wired with the three documentation tools."""
    cfg = config or ServerConfig.from_env()
    docs_index = index or DocsIndex.from_directory(cfg.corpus_dir)
    logger = configure_json_logging("p05.server", cfg.log_level)

    token_verifier = JwtTokenVerifier(cfg) if cfg.require_auth else None
    auth_settings = None
    if cfg.require_auth:
        issuer_url = cfg.jwt_issuer or "https://issuer.local"
        resource_url = f"http://{cfg.host}:{cfg.port}{cfg.mcp_path}"
        auth_settings = AuthSettings(
            issuer_url=AnyHttpUrl(issuer_url),
            resource_server_url=AnyHttpUrl(resource_url),
            validate_token_resource=False,
        )

    mcp = MCPServer(
        name="p05-docs-mcp-server",
        title="P05 Documentation MCP Server",
        description=(
            "Stateless MCP documentation server providing keyword search, "
            "section reading, and visibility-filtered source listing."
        ),
        version=SCHEMA_VERSION,
        token_verifier=token_verifier,
        auth=auth_settings,
        log_level=cfg.log_level if cfg.log_level in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"} else "INFO",
    )

    # AgentCore health probe. Without GET /ping it falls back to an MCP `ping` POST to /mcp,
    # which our auth layer answers with 401 and the runtime fails its health check.
    # Only reports liveness; no corpus data and no auth needed.
    started_at = int(time.time())

    @mcp.custom_route("/ping", methods=["GET"], include_in_schema=False)
    async def ping(_request):
        from starlette.responses import JSONResponse

        return JSONResponse({"status": "Healthy", "time_of_last_update": started_at})

    @mcp.tool(
        name="search_docs",
        description=(
            "Search the internal Markdown documentation corpus using BM25 keyword ranking. "
            "Returns at most k (1..10) ranked chunks with chunk_id, title, score, and a short snippet. "
            "Read a returned chunk with read_doc before citing it."
        ),
    )
    def search_docs(
        query: Annotated[
            str,
            Field(
                description="Search keywords or natural-language question (1 to 1500 characters)."
            ),
        ],
        k: Annotated[
            int,
            Field(
                description="Maximum number of ranked chunks to return (integer from 1 to 10)."
            ),
        ] = 5,
        tags: Annotated[
            list[str] | None,
            Field(
                description="Optional list of topic tags to narrow search results."
            ),
        ] = None,
        ctx: Context | None = None,
    ) -> dict[str, Any]:
        """Search documentation chunks by keyword query and optional topic tags."""
        headers = ctx.headers if ctx is not None else None
        return tool_search_docs(
            docs_index, config=cfg, logger=logger, query=query, k=k, tags=tags, headers=headers
        )

    @mcp.tool(
        name="read_doc",
        description=(
            "Read a specific documentation section or a document's table of contents. "
            "Pass doc_id and optional section slug (or 'doc-id#section-slug' as doc_id). "
            "Section content is bounded to 4,000 characters."
        ),
    )
    def read_doc(
        doc_id: Annotated[
            str,
            Field(
                description="Document identifier (e.g. 'api-key-rotation') or full chunk id ('doc-id#section')."
            ),
        ],
        section: Annotated[
            str | None,
            Field(
                description="Optional section slug to read; omit to return the document table of contents."
            ),
        ] = None,
        ctx: Context | None = None,
    ) -> dict[str, Any]:
        """Read one section of a Markdown document or inspect its table of contents."""
        headers = ctx.headers if ctx is not None else None
        return tool_read_doc(
            docs_index, config=cfg, logger=logger, doc_id=doc_id, section=section, headers=headers
        )

    @mcp.tool(
        name="list_sources",
        description=(
            "List available documentation files visible to the caller, optionally filtered by tag. "
            "Returns document ids, titles, tags, update dates, and section counts."
        ),
    )
    def list_sources(
        tag: Annotated[
            str | None,
            Field(
                description="Optional single tag name to filter the listed documents."
            ),
        ] = None,
        ctx: Context | None = None,
    ) -> dict[str, Any]:
        """List visible Markdown documents in the corpus."""
        headers = ctx.headers if ctx is not None else None
        return tool_list_sources(
            docs_index, config=cfg, logger=logger, tag=tag, headers=headers
        )

    return mcp, docs_index, cfg


def create_http_app(config: ServerConfig | None = None, index: DocsIndex | None = None):
    """Build the stateless Starlette ASGI app mounted at cfg.mcp_path."""
    mcp, _, cfg = create_mcp_server(config=config, index=index)
    return mcp.streamable_http_app(
        streamable_http_path=cfg.mcp_path,
        stateless_http=True,
        json_response=True,
        host=cfg.host,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the P05 MCP documentation server")
    parser.add_argument(
        "--transport",
        choices=("streamable-http", "stdio"),
        default="streamable-http",
    )
    args = parser.parse_args()

    mcp, docs_index, cfg = create_mcp_server()
    logger = configure_json_logging("p05.server", cfg.log_level)
    logger.info(
        "mcp_server_starting",
        extra={
            "transport": args.transport,
            "host": cfg.host,
            "port": cfg.port,
            "mcp_path": cfg.mcp_path,
            "document_count": docs_index.document_count,
            "chunk_count": docs_index.chunk_count,
            "require_auth": cfg.require_auth,
        },
    )
    if args.transport == "stdio":
        mcp.run("stdio")
    else:
        mcp.run(
            "streamable-http",
            host=cfg.host,
            port=cfg.port,
            streamable_http_path=cfg.mcp_path,
            stateless_http=True,
            json_response=True,
            transport_security=TransportSecuritySettings(
                enable_dns_rebinding_protection=False
            ),
        )


if __name__ == "__main__":
    main()
