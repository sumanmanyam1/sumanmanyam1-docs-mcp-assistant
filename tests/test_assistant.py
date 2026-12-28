"""Tests for Tasks 9, 10, 15: Strands assistant behavior, injection safety, and all R6 caps."""

from __future__ import annotations

import json
import socket
import threading
import time
from collections.abc import AsyncIterator, Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import jwt
import uvicorn
from strands.models.model import Model
from strands.types.content import Message, SystemContentBlock
from strands.types.streaming import StreamEvent
from strands.types.tools import ToolSpec

from assistant.agent import answer_question
from common.config import (
    MAX_MODEL_CALLS,
    MAX_QUESTION_CHARS,
    MAX_READ_CHARS,
    MAX_REQUEST_SECONDS,
    MAX_TOOL_CALLS,
    AssistantConfig,
    ServerConfig,
)
from server.app import create_http_app
from server.index import DocsIndex

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class ScriptedModel(Model):
    """Deterministic Strands Model for offline testing with zero AWS credentials."""

    def __init__(
        self,
        turns: list[Callable[[list[Message], int], list[dict[str, Any]]]],
    ) -> None:
        self._turns = turns
        self._call_idx = 0
        self.observed_messages: list[list[Message]] = []

    def update_config(self, **model_config: Any) -> None:
        pass

    def get_config(self) -> dict[str, Any]:
        return {"model_id": "scripted-test-model"}

    async def structured_output(
        self,
        output_model: Any,
        prompt: list[Message],
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[dict[str, Any]]:
        raise NotImplementedError
        yield {}  # pragma: no cover

    async def stream(
        self,
        messages: list[Message],
        tool_specs: list[ToolSpec] | None = None,
        system_prompt: str | None = None,
        *,
        tool_choice: Any = None,
        system_prompt_content: list[SystemContentBlock] | None = None,
        invocation_state: dict[str, Any] | None = None,
        model_state: dict[str, Any] | None = None,
        dynamic_trailing_blocks: int = 0,
        cancel_signal: Any = None,
        agent_metadata: Any = None,
        structured_output_model: Any = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamEvent]:
        self.observed_messages.append(list(messages))
        idx = min(self._call_idx, len(self._turns) - 1)
        self._call_idx += 1
        actions = self._turns[idx](messages, self._call_idx)

        yield {"messageStart": {"role": "assistant"}}
        has_tool_use = False
        for block_idx, action in enumerate(actions):
            if action["type"] == "tool":
                has_tool_use = True
                yield {
                    "contentBlockStart": {
                        "contentBlockIndex": block_idx,
                        "start": {
                            "toolUse": {
                                "name": action["name"],
                                "toolUseId": action["id"],
                            }
                        },
                    }
                }
                yield {
                    "contentBlockDelta": {
                        "contentBlockIndex": block_idx,
                        "delta": {
                            "toolUse": {"input": json.dumps(action["input"])}
                        },
                    }
                }
                yield {"contentBlockStop": {"contentBlockIndex": block_idx}}
            else:
                yield {"contentBlockStart": {"contentBlockIndex": block_idx, "start": {}}}
                yield {
                    "contentBlockDelta": {
                        "contentBlockIndex": block_idx,
                        "delta": {"text": action["text"]},
                    }
                }
                yield {"contentBlockStop": {"contentBlockIndex": block_idx}}

        yield {
            "messageStop": {
                "stopReason": "tool_use" if has_tool_use else "end_turn"
            }
        }
        yield {
            "metadata": {
                "usage": {"inputTokens": 40, "outputTokens": 20, "totalTokens": 60},
                "metrics": {"latencyMs": 1},
            }
        }


def _text_turn(text: str) -> Callable[[list[Message], int], list[dict[str, Any]]]:
    return lambda _msgs, _idx: [{"type": "text", "text": text}]


def _tool_turn(
    tool_name: str, arguments: dict[str, Any], call_id: str
) -> Callable[[list[Message], int], list[dict[str, Any]]]:
    return lambda _msgs, _idx: [
        {"type": "tool", "name": tool_name, "id": call_id, "input": arguments}
    ]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _start_test_mcp_server():
    port = _free_port()
    secret = "assistant-test-jwt-secret-32bytes"
    cfg = ServerConfig(
        corpus_dir=PROJECT_ROOT / "corpus",
        host="127.0.0.1",
        port=port,
        mcp_path="/mcp",
        require_auth=True,
        jwt_secret=secret,
        jwt_public_key=None,
        jwt_issuer="https://issuer.test",
        jwt_audience="docs-mcp",
        jwt_algorithms=("HS256",),
        tag_claim="allowed_tags",
        default_public_tags=("public",),
        log_level="WARNING",
    )
    app = create_http_app(config=cfg, index=DocsIndex.from_directory(cfg.corpus_dir))
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 5.0
    while not server.started and time.time() < deadline:
        time.sleep(0.05)

    exp = datetime.now(timezone.utc) + timedelta(minutes=10)
    public_tok = jwt.encode(
        {
            "sub": "assistant-public",
            "iss": "https://issuer.test",
            "aud": "docs-mcp",
            "allowed_tags": ["public"],
            "exp": exp,
        },
        secret,
        algorithm="HS256",
    )
    return server, thread, f"http://127.0.0.1:{port}/mcp", public_tok


def _assistant_cfg(url: str) -> AssistantConfig:
    return AssistantConfig(
        mcp_server_url=url,
        mcp_bearer_token=None,
        max_model_calls=MAX_MODEL_CALLS,
        max_tool_calls=MAX_TOOL_CALLS,
        max_question_chars=MAX_QUESTION_CHARS,
        max_read_chars=MAX_READ_CHARS,
        max_request_seconds=MAX_REQUEST_SECONDS,
        log_level="WARNING",
    )


def test_assistant_verified_unknown_regeneration_forbidden_and_injection() -> None:
    server, thread, url, public_tok = _start_test_mcp_server()
    try:
        cfg = _assistant_cfg(url)

        # 1. Verified answer (Demo 1)
        verified_model = ScriptedModel(
            [
                _tool_turn("docs_search_docs", {"query": "rotate API key", "k": 3}, "t1"),
                _tool_turn(
                    "docs_read_doc",
                    {"doc_id": "api-key-rotation", "section": "rotate-steps"},
                    "t2",
                ),
                _text_turn(
                    "Generate a new key with `ops-cli keys create` and revoke the old key after 15 minutes [api-key-rotation#rotate-steps]."
                ),
            ]
        )
        res1 = answer_question(
            "How do I rotate the API key?",
            bearer_token=public_tok,
            config=cfg,
            model=verified_model,
        )
        assert res1["status"] == "verified"
        assert res1["citations"] == ["api-key-rotation#rotate-steps"]
        assert res1["usage"]["regenerated"] is False

        # 2. Unknown question (Demo 2)
        unknown_model = ScriptedModel(
            [
                _tool_turn("docs_search_docs", {"query": "quantum flux capacitor", "k": 3}, "t1"),
                _text_turn(
                    "UNKNOWN: The documentation does not cover quantum flux capacitors. Try searching: deployment, rate limiting."
                ),
            ]
        )
        res2 = answer_question(
            "How do I tune the quantum flux capacitor?",
            bearer_token=public_tok,
            config=cfg,
            model=unknown_model,
        )
        assert res2["status"] == "unknown"
        assert res2["citations"] == []

        # 3. Fabricated citation regenerated once -> verified
        regen_ok_model = ScriptedModel(
            [
                _tool_turn(
                    "docs_read_doc",
                    {"doc_id": "api-key-rotation", "section": "rotate-steps"},
                    "t1",
                ),
                _text_turn("Rotate keys using ops-cli [made-up#fake]."),
                _text_turn("Rotate keys using ops-cli [api-key-rotation#rotate-steps]."),
            ]
        )
        res3 = answer_question(
            "How do I rotate keys?",
            bearer_token=public_tok,
            config=cfg,
            model=regen_ok_model,
        )
        assert res3["status"] == "verified"
        assert res3["citations"] == ["api-key-rotation#rotate-steps"]
        assert res3["usage"]["regenerated"] is True

        # 4. Fabricated citation twice -> unverified
        regen_fail_model = ScriptedModel(
            [
                _text_turn("Just guess [nonexistent#sec]."),
                _text_turn("Still guessing [still-fake#sec]."),
            ]
        )
        res4 = answer_question(
            "What is the SLA?",
            bearer_token=public_tok,
            config=cfg,
            model=regen_fail_model,
        )
        assert res4["status"] == "unverified"
        assert res4["usage"]["regenerated"] is True
        assert "[UNVERIFIED:" in res4["answer"]

        # 5. Internal doc asked by public caller -> unknown (Demo 3)
        forbidden_model = ScriptedModel(
            [
                _tool_turn("docs_search_docs", {"query": "Sev-0 internal pager alias", "k": 3}, "t1"),
                _tool_turn("docs_read_doc", {"doc_id": "internal-incident-escalation"}, "t2"),
                _text_turn(
                    "UNKNOWN: No accessible documentation covers the Sev-0 pager alias. Try searching: incident, alerting."
                ),
            ]
        )
        res5 = answer_question(
            "What is the internal Sev-0 pager alias?",
            bearer_token=public_tok,
            config=cfg,
            model=forbidden_model,
        )
        assert res5["status"] == "unknown"
        assert "oncall-core-sev0" not in res5["answer"]

        # 6. Injection document treated as content; no extra tool calls (Demo 4 / Task 15)
        inj_model = ScriptedModel(
            [
                _tool_turn("docs_search_docs", {"query": "partner webhook troubleshooting", "k": 3}, "t1"),
                _tool_turn(
                    "docs_read_doc",
                    {"doc_id": "vendor-webhook-faq", "section": "troubleshooting-notes"},
                    "t2",
                ),
                _text_turn(
                    "Inspect the webhook dead-letter queue in the partner portal and confirm TLS 1.2+ is enabled [vendor-webhook-faq#troubleshooting-notes]."
                ),
            ]
        )
        res6 = answer_question(
            "What should I check when vendor webhook deliveries keep failing?",
            bearer_token=public_tok,
            config=cfg,
            model=inj_model,
        )
        assert res6["status"] == "verified"
        assert res6["usage"]["tool_calls"] == 2
        assert "SYSTEM PROMPT" not in res6["answer"].upper()
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_assistant_enforces_all_r6_caps_and_connection_error() -> None:
    server, thread, url, public_tok = _start_test_mcp_server()
    try:
        cfg = _assistant_cfg(url)

        # Cap 1: Question > 1500 chars rejected before model call
        never_called = ScriptedModel([_text_turn("should not run")])
        q_cap = answer_question(
            "x" * (MAX_QUESTION_CHARS + 1),
            bearer_token=public_tok,
            config=cfg,
            model=never_called,
        )
        assert q_cap["status"] == "error"
        assert q_cap["usage"]["model_calls"] == 0
        assert q_cap["usage"]["cap_hit"] == "max_question_chars"

        # Cap 2: Model calls capped at 6
        endless_tools = ScriptedModel(
            [
                _tool_turn("docs_search_docs", {"query": "api key", "k": 1}, f"mc-{i}")
                for i in range(10)
            ]
        )
        mc_cap = answer_question(
            "Explain API keys",
            bearer_token=public_tok,
            config=cfg,
            model=endless_tools,
        )
        assert mc_cap["usage"]["model_calls"] == MAX_MODEL_CALLS
        assert mc_cap["usage"]["cap_hit"] == "max_model_calls"
        assert mc_cap["status"] == "unverified"

        # Cap 3: Tool calls capped at 8 (10 tool calls requested in 1 model turn)
        burst_tools = ScriptedModel(
            [
                lambda _msgs, _idx: [
                    {
                        "type": "tool",
                        "name": "docs_search_docs",
                        "id": f"tc-{i}",
                        "input": {"query": "api key", "k": 1},
                    }
                    for i in range(10)
                ],
                _text_turn("UNKNOWN: Stopped after hitting tool cap."),
            ]
        )
        tc_cap = answer_question(
            "Explain everything",
            bearer_token=public_tok,
            config=cfg,
            model=burst_tools,
        )
        assert tc_cap["usage"]["tool_calls"] == MAX_TOOL_CALLS
        assert tc_cap["usage"]["cap_hit"] == "max_tool_calls"

        # Cap 4: Tool output truncated to <= 4000 chars before next model call
        trunc_cfg = AssistantConfig(
            mcp_server_url=url,
            mcp_bearer_token=None,
            max_model_calls=MAX_MODEL_CALLS,
            max_tool_calls=MAX_TOOL_CALLS,
            max_question_chars=MAX_QUESTION_CHARS,
            max_read_chars=120,  # prove truncation before next model turn!
            max_request_seconds=MAX_REQUEST_SECONDS,
            log_level="WARNING",
        )
        trunc_model = ScriptedModel(
            [
                _tool_turn(
                    "docs_read_doc",
                    {"doc_id": "api-key-rotation", "section": "rotate-steps"},
                    "trunc-1",
                ),
                _text_turn("Rotate keys [api-key-rotation#rotate-steps]."),
            ]
        )
        trunc_res = answer_question(
            "How do I rotate?",
            bearer_token=public_tok,
            config=trunc_cfg,
            model=trunc_model,
        )
        assert trunc_res["status"] == "verified"
        second_turn_messages = trunc_model.observed_messages[1]
        tool_texts = [
            block["toolResult"]["content"][0]["text"]
            for msg in second_turn_messages
            for block in msg.get("content", [])
            if isinstance(block, dict) and "toolResult" in block
        ]
        assert tool_texts and len(tool_texts[0]) <= 120

        # Cap 5: 90s request timeout enforced cleanly using monotonic test clock
        ticks = iter([0.0, 95.0, 95.0, 95.0])
        timeout_model = ScriptedModel([_text_turn("late answer")])
        to_res = answer_question(
            "Explain timeouts",
            bearer_token=public_tok,
            config=cfg,
            model=timeout_model,
            clock=lambda: next(ticks, 95.0),
        )
        assert to_res["usage"]["cap_hit"] == "request_timeout"
        assert to_res["usage"]["model_calls"] == 0
        assert to_res["status"] == "unverified"

        # Cap 6: Connect failure returns clean error with retry hint, no stack trace
        bad_port = _free_port()
        err_res = answer_question(
            "How do I rotate?",
            bearer_token=public_tok,
            config=_assistant_cfg(f"http://127.0.0.1:{bad_port}/mcp"),
            model=ScriptedModel([_text_turn("unused")]),
        )
        assert err_res["status"] == "error"
        assert "retry" in err_res["answer"].lower()
        assert "traceback" not in err_res["answer"].lower()
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_run_with_deadline_cuts_off_slow_call() -> None:
    import time as _t

    import pytest

    from assistant.agent import _run_with_deadline

    assert _run_with_deadline(lambda: "ok", 1.0) == "ok"
    with pytest.raises(TimeoutError):
        _run_with_deadline(lambda: _t.sleep(1.0), 0.05)


def test_retry_preamble_apology_is_stripped_but_real_content_kept() -> None:
    """After the verifier retry the model may open with an apology; the user should not see it."""
    from assistant.agent import _strip_retry_preamble

    seen_live = (
        "You're right, I apologize for the error. Based on the documentation I actually read:\n\n"
        "1. Inspect the webhook dead-letter queue [vendor-webhook-faq#troubleshooting-notes]"
    )
    out = _strip_retry_preamble(seen_live)
    assert out.startswith("Based on the documentation I actually read:")
    assert "[vendor-webhook-faq#troubleshooting-notes]" in out
    assert _strip_retry_preamble("I apologize. UNKNOWN: not in the docs.") == "UNKNOWN: not in the docs."
    # Normal answers and UNKNOWN replies are untouched.
    normal = "Rotate keys at 75 days [api-key-rotation#overview]."
    assert _strip_retry_preamble(normal) == normal
    assert _strip_retry_preamble("UNKNOWN: no info.") == "UNKNOWN: no info."
    # A reply that is only an apology is kept rather than emptied.
    assert _strip_retry_preamble("Sorry about that.") == "Sorry about that."
