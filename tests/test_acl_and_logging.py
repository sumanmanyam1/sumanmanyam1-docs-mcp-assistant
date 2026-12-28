"""Tests for Tasks 12, 13 & 14: tag ACLs, missing==forbidden, list_sources, and query-hashed logging."""

from __future__ import annotations

import io
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt

from common.config import ServerConfig
from common.logging_utils import JsonLogFormatter, hash_text
from server.acl import CallerContext, JwtTokenVerifier, resolve_caller_context
from server.app import tool_list_sources, tool_read_doc, tool_search_docs
from server.index import DocsIndex

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _test_config(secret: str = "unit-test-acl-secret-32bytes-min") -> ServerConfig:
    return ServerConfig(
        corpus_dir=PROJECT_ROOT / "corpus",
        host="127.0.0.1",
        port=8000,
        mcp_path="/mcp",
        require_auth=True,
        jwt_secret=secret,
        jwt_public_key=None,
        jwt_issuer="https://issuer.test",
        jwt_audience="docs-mcp",
        jwt_algorithms=("HS256",),
        tag_claim="allowed_tags",
        default_public_tags=("public",),
        log_level="INFO",
    )


def _capture_logger() -> tuple[logging.Logger, io.StringIO]:
    buf = io.StringIO()
    logger = logging.getLogger(f"p05.test.server.{id(buf)}")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(buf)
    handler.setFormatter(JsonLogFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger, buf


def test_jwt_claims_control_tags_and_reject_invalid_tokens() -> None:
    secret = "unit-test-acl-secret-32bytes-min"
    cfg = _test_config(secret)
    verifier = JwtTokenVerifier(cfg)

    valid_tok = jwt.encode(
        {
            "sub": "assistant-1",
            "iss": "https://issuer.test",
            "aud": "docs-mcp",
            "allowed_tags": ["public", "internal"],
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        secret,
        algorithm="HS256",
    )
    ctx = resolve_caller_context(cfg, headers={"Authorization": f"Bearer {valid_tok}"})
    assert ctx.authenticated is True
    assert ctx.caller_id == "assistant-1"
    assert ctx.allowed_tags == frozenset({"public", "internal"})

    expired_tok = jwt.encode(
        {
            "sub": "assistant-1",
            "iss": "https://issuer.test",
            "aud": "docs-mcp",
            "allowed_tags": ["internal"],
            "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
        },
        secret,
        algorithm="HS256",
    )
    assert verifier.decode_token(expired_tok) is None
    fallback = resolve_caller_context(
        cfg, headers={"Authorization": f"Bearer {expired_tok}"}
    )
    assert fallback.authenticated is False
    assert fallback.allowed_tags == frozenset({"public"})


def test_public_caller_cannot_see_internal_docs_or_snippets_and_forbidden_equals_missing() -> None:
    cfg = _test_config()
    idx = DocsIndex.from_directory(cfg.corpus_dir)
    logger, _ = _capture_logger()

    public_caller = CallerContext("pub-user", frozenset({"public"}), True)
    internal_caller = CallerContext("int-user", frozenset({"public", "internal"}), True)

    # Search with internal keywords as public caller (even requesting tags=["internal"])
    pub_search = tool_search_docs(
        idx,
        cfg,
        logger,
        query="oncall-core-sev0 Shamir Quorum BreakGlassAdmin",
        k=10,
        tags=["internal"],
        caller=public_caller,
    )
    assert pub_search["total"] == 0
    assert pub_search["results"] == []

    # Same query as internal caller finds internal docs
    int_search = tool_search_docs(
        idx,
        cfg,
        logger,
        query="oncall-core-sev0 Shamir Quorum",
        k=5,
        caller=internal_caller,
    )
    assert int_search["total"] >= 1
    assert any(r["doc_id"].startswith("internal-") for r in int_search["results"])

    # Forbidden doc read is indistinguishable from non-existent doc read
    forbidden_read = tool_read_doc(
        idx, cfg, logger, doc_id="internal-incident-escalation", caller=public_caller
    )
    missing_read = tool_read_doc(
        idx, cfg, logger, doc_id="nonexistent-doc-xyz", caller=public_caller
    )
    assert forbidden_read["error"] == missing_read["error"] == "not_found"
    assert set(forbidden_read) == set(missing_read)
    assert "internal" not in forbidden_read["message"].lower() or "internal-incident-escalation" in forbidden_read["message"]
    assert (
        forbidden_read["message"].replace("internal-incident-escalation", "X")
        == missing_read["message"].replace("nonexistent-doc-xyz", "X")
    )

    # list_sources respects tag visibility
    pub_list = tool_list_sources(idx, cfg, logger, tag="internal", caller=public_caller)
    assert pub_list["total"] == 0
    int_list = tool_list_sources(idx, cfg, logger, tag="internal", caller=internal_caller)
    assert int_list["total"] >= 5


def test_server_logs_required_fields_and_never_logs_raw_query() -> None:
    cfg = _test_config()
    idx = DocsIndex.from_directory(cfg.corpus_dir)
    logger, buf = _capture_logger()
    caller = CallerContext("caller-42", frozenset({"public"}), True)
    secret_query = "unique-canary-query-how-to-rotate-api-key"

    tool_search_docs(idx, cfg, logger, query=secret_query, k=3, caller=caller)
    tool_read_doc(
        idx, cfg, logger, doc_id="api-key-rotation", section="rotate-steps", caller=caller
    )
    tool_list_sources(idx, cfg, logger, tag="security", caller=caller)

    raw_logs = buf.getvalue()
    assert secret_query not in raw_logs
    lines = [json.loads(line) for line in raw_logs.strip().splitlines()]
    assert len(lines) == 3

    search_log = lines[0]
    assert search_log["tool_name"] == "search_docs"
    assert isinstance(search_log["duration_ms"], float)
    assert search_log["result_count"] >= 1
    assert search_log["caller_id"] == "caller-42"
    assert search_log["allowed_tags"] == ["public"]
    assert search_log["query_hash"] == hash_text(secret_query)


def test_jwt_algorithm_confusion_is_rejected_cleanly() -> None:
    from dataclasses import replace

    cfg = replace(
        _test_config(),
        jwt_secret=None,
        jwt_public_key="-----BEGIN PUBLIC KEY-----\nnot-a-real-key\n-----END PUBLIC KEY-----",
        jwt_algorithms=("HS256", "RS256"),
    )
    forged = jwt.encode({"sub": "x", "aud": "docs-mcp", "iss": "https://issuer.test"},
                        "unit-test-acl-secret-32bytes-min", algorithm="HS256")
    verifier = JwtTokenVerifier(cfg)
    assert verifier.decode_token(forged) is None
    assert verifier.decode_token("garbage") is None
    # Secret configured with only asymmetric algorithms: nothing usable.
    only_rsa = replace(_test_config(), jwt_algorithms=("RS256",))
    assert JwtTokenVerifier(only_rsa).decode_token(forged) is None
