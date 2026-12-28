"""Tests for Task 11: BedrockAgentCoreApp entrypoint, schema assertion, and safe errors."""

from __future__ import annotations

from starlette.testclient import TestClient

import assistant.entrypoint as ep
from assistant.entrypoint import app, handle_payload
from common.config import (
    MAX_MODEL_CALLS,
    MAX_QUESTION_CHARS,
    MAX_READ_CHARS,
    MAX_REQUEST_SECONDS,
    MAX_TOOL_CALLS,
    AssistantConfig,
)
from tests.test_assistant import ScriptedModel, _free_port, _start_test_mcp_server, _text_turn, _tool_turn


def _assert_result_schema(res: dict) -> None:
    assert set(res) == {"answer", "citations", "status", "usage"}
    assert isinstance(res["answer"], str)
    assert isinstance(res["citations"], list)
    assert res["status"] in {"verified", "unverified", "unknown", "error"}
    assert isinstance(res["usage"], dict)
    assert "traceback" not in res["answer"].lower()


def test_entrypoint_rejects_invalid_payloads_without_stack_trace() -> None:
    for bad in ("not-a-dict", {}, {"question": "   "}, {"question": 123}):
        res = handle_payload(bad)
        _assert_result_schema(res)
        assert res["status"] == "error"


def test_entrypoint_returns_retry_hint_on_mcp_connection_failure() -> None:
    bad_port = _free_port()
    cfg = AssistantConfig(
        mcp_server_url=f"http://127.0.0.1:{bad_port}/mcp",
        mcp_bearer_token=None,
        max_model_calls=MAX_MODEL_CALLS,
        max_tool_calls=MAX_TOOL_CALLS,
        max_question_chars=MAX_QUESTION_CHARS,
        max_read_chars=MAX_READ_CHARS,
        max_request_seconds=MAX_REQUEST_SECONDS,
        log_level="WARNING",
    )
    res = handle_payload(
        {"question": "How do I rotate the API key?"},
        config=cfg,
        model=ScriptedModel([_text_turn("unused")]),
    )
    _assert_result_schema(res)
    assert res["status"] == "error"
    assert "retry" in res["answer"].lower()


def test_agentcore_http_invocations_and_ping_endpoints(monkeypatch) -> None:
    server, thread, url, public_tok = _start_test_mcp_server()
    try:
        cfg = AssistantConfig(
            mcp_server_url=url,
            mcp_bearer_token=None,
            max_model_calls=MAX_MODEL_CALLS,
            max_tool_calls=MAX_TOOL_CALLS,
            max_question_chars=MAX_QUESTION_CHARS,
            max_read_chars=MAX_READ_CHARS,
            max_request_seconds=MAX_REQUEST_SECONDS,
            log_level="WARNING",
        )
        scripted = ScriptedModel(
            [
                _tool_turn(
                    "docs_read_doc",
                    {"doc_id": "api-key-rotation", "section": "rotate-steps"},
                    "ep-1",
                ),
                _text_turn("Use `ops-cli keys create` [api-key-rotation#rotate-steps]."),
            ]
        )

        monkeypatch.setattr(
            ep,
            "invoke",
            lambda payload, context=None: handle_payload(
                payload, context, config=cfg, model=scripted
            ),
        )
        # Re-register the patched handler on app for ASGI TestClient verification
        orig_handler = app.handlers["main"]
        app.handlers["main"] = lambda payload, context=None: handle_payload(
            payload, context, config=cfg, model=scripted
        )
        try:
            client = TestClient(app)
            ui_resp = client.get("/")
            assert ui_resp.status_code == 200
            assert "text/html" in ui_resp.headers["content-type"]
            assert "P05 Documentation Assistant" in ui_resp.text
            assert "/invocations" in ui_resp.text

            ping = client.get("/ping")
            assert ping.status_code == 200

            resp = client.post(
                "/invocations",
                json={"question": "How do I rotate the API key?"},
                headers={"Authorization": f"Bearer {public_tok}"},
            )
            assert resp.status_code == 200
            body = resp.json()
            _assert_result_schema(body)
            assert body["status"] == "verified"
            assert body["citations"] == ["api-key-rotation#rotate-steps"]
        finally:
            app.handlers["main"] = orig_handler
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_entrypoint_missing_model_env_returns_clean_config_error(monkeypatch) -> None:
    monkeypatch.delenv("MODEL_ID", raising=False)
    monkeypatch.delenv("AWS_REGION", raising=False)
    monkeypatch.delenv("AWS_DEFAULT_REGION", raising=False)

    res = handle_payload({"question": "How do I rotate the API key?"})
    _assert_result_schema(res)
    assert res["status"] == "error"
    assert "MODEL_ID" in res["answer"]
