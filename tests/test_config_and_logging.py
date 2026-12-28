"""Tests for Task 1: env config loading, no hard-coded model/region, JSON logging."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from common.config import (
    MAX_MODEL_CALLS,
    MAX_QUESTION_CHARS,
    MAX_READ_CHARS,
    MAX_REQUEST_SECONDS,
    MAX_SEARCH_RESULTS,
    MAX_TOOL_CALLS,
    AssistantConfig,
    ConfigError,
    ModelConfig,
    ServerConfig,
)
from common.logging_utils import JsonLogFormatter, configure_json_logging, hash_text

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_model_config_requires_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MODEL_ID", raising=False)
    monkeypatch.delenv("AWS_REGION", raising=False)
    monkeypatch.delenv("AWS_DEFAULT_REGION", raising=False)

    with pytest.raises(ConfigError, match="MODEL_ID"):
        ModelConfig.from_env()


def test_model_config_reads_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_ID", "fake-model-id")
    monkeypatch.setenv("AWS_REGION", "fake-region-1")

    cfg = ModelConfig.from_env()
    assert cfg.model_id == "fake-model-id"
    assert cfg.region == "fake-region-1"


def test_no_hardcoded_model_id_or_region_in_source() -> None:
    forbidden_fragments = (
        "anthropic.claude",
        "us.anthropic.",
        "apac.anthropic.",
        "ap-south-1",
        "us-east-1",
        "us-west-2",
    )
    for folder in ("common", "server", "assistant"):
        for py_file in (PROJECT_ROOT / folder).rglob("*.py"):
            text = py_file.read_text(encoding="utf-8")
            for fragment in forbidden_fragments:
                assert fragment not in text, f"{fragment!r} found in {py_file}"


def test_hard_caps_match_requirements() -> None:
    assert MAX_MODEL_CALLS == 6
    assert MAX_TOOL_CALLS == 8
    assert MAX_SEARCH_RESULTS == 10
    assert MAX_READ_CHARS == 4000
    assert MAX_QUESTION_CHARS == 1500
    assert MAX_REQUEST_SECONDS == 90.0


def test_assistant_and_server_config_enforce_cap_ceilings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_MODEL_CALLS", "99")
    monkeypatch.setenv("MAX_TOOL_CALLS", "99")
    monkeypatch.setenv("MAX_READ_CHARS", "99999")
    monkeypatch.setenv("MAX_QUESTION_CHARS", "99999")
    monkeypatch.setenv("MAX_REQUEST_SECONDS", "999")

    acfg = AssistantConfig.from_env()
    assert acfg.max_model_calls == MAX_MODEL_CALLS
    assert acfg.max_tool_calls == MAX_TOOL_CALLS
    assert acfg.max_read_chars == MAX_READ_CHARS
    assert acfg.max_question_chars == MAX_QUESTION_CHARS
    assert acfg.max_request_seconds == MAX_REQUEST_SECONDS

    scfg = ServerConfig.from_env()
    assert scfg.port == 8000
    assert scfg.mcp_path == "/mcp"


def test_json_logging_redacts_sensitive_fields_and_hashes_queries() -> None:
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="p05.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="tool_call",
        args=(),
        exc_info=None,
    )
    record.query = "secret raw query"
    record.token = "eyJhbGciOiJIUzI1NiJ9.secret"
    record.query_hash = hash_text("how do I rotate the API key?")
    record.tool_name = "search_docs"

    line = formatter.format(record)
    parsed = json.loads(line)
    assert parsed["message"] == "tool_call"
    assert parsed["tool_name"] == "search_docs"
    assert parsed["query"] == "[REDACTED]"
    assert parsed["token"] == "[REDACTED]"
    assert parsed["query_hash"] == hash_text("how do I rotate the API key?")
    assert len(parsed["query_hash"]) == 16


def test_configure_json_logging_returns_logger() -> None:
    logger = configure_json_logging("p05.unit", "DEBUG")
    assert logger.level == logging.DEBUG
