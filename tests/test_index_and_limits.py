"""Tests for Tasks 2 & 3: Markdown indexing, BM25 ranking, limits, and structured errors."""

from __future__ import annotations

import logging
from pathlib import Path

from common.config import MAX_QUESTION_CHARS, MAX_READ_CHARS, ServerConfig
from server.acl import CallerContext
from server.app import tool_list_sources, tool_read_doc, tool_search_docs
from server.index import DocsIndex, parse_markdown_document


def _write_sample_corpus(tmp_path: Path) -> Path:
    (tmp_path / "api-key-rotation.md").write_text(
        """---
title: API Key Rotation Guide
tags: [public, security]
updated: 2026-10-01
---
# API Key Rotation Guide

Rotate service API keys every 90 days.

## Rotate Steps

Run the key-rotation CLI command to issue a new key, update the secret store, and revoke the old key after 24 hours.

## Emergency Revocation

If a key leaks, run `rotate-key --revoke-immediately` to terminate all active sessions.
""",
        encoding="utf-8",
    )
    (tmp_path / "deploy-guide.md").write_text(
        """---
title: Deployment Runbook
tags: [public, operations]
updated: 2026-10-05
---
## Pre-flight Checklist

Verify environment variables MODEL_ID and AWS_REGION before starting the container.

## Long Section

""" + ("word " * 1200),
        encoding="utf-8",
    )
    (tmp_path / "incident-playbook.md").write_text(
        """---
title: Internal Incident Response Playbook
tags: [internal, security]
updated: 2026-10-10
---
## Escalation Matrix

Page the primary on-call engineer via internal-pager-channel within 15 minutes.
""",
        encoding="utf-8",
    )
    return tmp_path


def _cfg(corpus_dir: Path) -> ServerConfig:
    return ServerConfig(
        corpus_dir=corpus_dir,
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


def test_parse_markdown_document_assigns_deterministic_chunk_ids(tmp_path: Path) -> None:
    corpus = _write_sample_corpus(tmp_path)
    doc = parse_markdown_document(corpus / "api-key-rotation.md")
    assert doc.doc_id == "api-key-rotation"
    assert doc.title == "API Key Rotation Guide"
    assert doc.tags == ("public", "security")
    assert doc.updated == "2026-10-01"
    chunk_ids = [c.chunk_id for c in doc.chunks]
    assert chunk_ids == [
        "api-key-rotation#api-key-rotation-guide",
        "api-key-rotation#rotate-steps",
        "api-key-rotation#emergency-revocation",
    ]


def test_search_docs_ranks_matching_chunk_and_respects_k(tmp_path: Path) -> None:
    corpus = _write_sample_corpus(tmp_path)
    idx = DocsIndex.from_directory(corpus)
    cfg = _cfg(corpus)
    logger = logging.getLogger("test.index")
    caller = CallerContext("u1", frozenset({"public"}), True)

    res = tool_search_docs(
        idx, cfg, logger, query="how do I rotate the API key", k=2, caller=caller
    )
    assert "error" not in res
    assert len(res["results"]) <= 2
    assert res["results"][0]["doc_id"] == "api-key-rotation"


def test_read_doc_returns_toc_section_and_shorthand_and_bounds_length(
    tmp_path: Path,
) -> None:
    corpus = _write_sample_corpus(tmp_path)
    idx = DocsIndex.from_directory(corpus)
    cfg = _cfg(corpus)
    logger = logging.getLogger("test.read")
    caller = CallerContext("u1", frozenset({"public"}), True)

    toc = tool_read_doc(idx, cfg, logger, doc_id="api-key-rotation", caller=caller)
    assert toc["mode"] == "toc"
    assert len(toc["sections"]) == 3

    sec = tool_read_doc(
        idx, cfg, logger, doc_id="api-key-rotation", section="rotate-steps", caller=caller
    )
    assert sec["mode"] == "section"
    assert sec["chunk_id"] == "api-key-rotation#rotate-steps"
    assert "revoke the old key" in sec["text"]
    assert sec["truncated"] is False

    shorthand = tool_read_doc(
        idx, cfg, logger, doc_id="api-key-rotation#emergency-revocation", caller=caller
    )
    assert shorthand["chunk_id"] == "api-key-rotation#emergency-revocation"

    long_sec = tool_read_doc(
        idx, cfg, logger, doc_id="deploy-guide", section="long-section", caller=caller
    )
    assert long_sec["truncated"] is True
    assert len(long_sec["text"]) <= MAX_READ_CHARS


def test_structured_errors_for_invalid_oversized_and_unknown_inputs(
    tmp_path: Path,
) -> None:
    corpus = _write_sample_corpus(tmp_path)
    idx = DocsIndex.from_directory(corpus)
    cfg = _cfg(corpus)
    logger = logging.getLogger("test.errors")
    caller = CallerContext("u1", frozenset({"public"}), True)

    empty_q = tool_search_docs(idx, cfg, logger, query="   ", k=5, caller=caller)
    assert empty_q["error"] == "invalid_input"

    big_q = tool_search_docs(
        idx, cfg, logger, query="a" * (MAX_QUESTION_CHARS + 1), k=5, caller=caller
    )
    assert big_q["error"] == "input_too_large"

    bad_k = tool_search_docs(idx, cfg, logger, query="rotate", k=11, caller=caller)
    assert bad_k["error"] == "limit_exceeded"

    zero_k = tool_search_docs(idx, cfg, logger, query="rotate", k=0, caller=caller)
    assert zero_k["error"] == "invalid_input"

    missing_doc = tool_read_doc(idx, cfg, logger, doc_id="does-not-exist", caller=caller)
    assert missing_doc["error"] == "not_found"

    missing_sec = tool_read_doc(
        idx, cfg, logger, doc_id="api-key-rotation", section="no-such-sec", caller=caller
    )
    assert missing_sec["error"] == "not_found"

    empty_doc = tool_read_doc(idx, cfg, logger, doc_id="", caller=caller)
    assert empty_doc["error"] == "invalid_input"

    big_doc = tool_read_doc(idx, cfg, logger, doc_id="x" * 201, caller=caller)
    assert big_doc["error"] == "input_too_large"

    bad_tag = tool_list_sources(idx, cfg, logger, tag="t" * 65, caller=caller)
    assert bad_tag["error"] == "input_too_large"
