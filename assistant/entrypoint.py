"""HTTP entrypoint for the assistant runtime using BedrockAgentCoreApp (R8.2, Task 11)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from bedrock_agentcore.runtime import BedrockAgentCoreApp, RequestContext
from starlette.requests import Request
from starlette.responses import HTMLResponse
from strands.models.model import Model

from assistant.agent import answer_question
from common.config import AssistantConfig, ConfigError
from common.logging_utils import configure_json_logging

app = BedrockAgentCoreApp()
_UI_HTML_PATH = Path(__file__).resolve().parent / "ui.html"


def _extract_bearer_token(context: RequestContext | None) -> str | None:
    if context is None or not context.request_headers:
        return None
    for key, value in context.request_headers.items():
        if key.lower() == "authorization" and isinstance(value, str):
            if value.lower().startswith("bearer "):
                return value[7:].strip() or None
    return None


def _error_response(message: str) -> dict[str, Any]:
    return {
        "answer": message,
        "citations": [],
        "status": "error",
        "usage": {
            "model_calls": 0,
            "tool_calls": 0,
            "duration_ms": 0.0,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "regenerated": False,
            "cap_hit": None,
        },
    }


def handle_payload(
    payload: Any,
    context: RequestContext | None = None,
    *,
    config: AssistantConfig | None = None,
    model: Model | None = None,
    mcp_client_factory: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Validate incoming HTTP payload and run the assistant safely without stack traces."""
    cfg = config or AssistantConfig.from_env()
    logger = configure_json_logging("p05.entrypoint", cfg.log_level)

    if not isinstance(payload, dict):
        return _error_response("Request payload must be a JSON object with a 'question' field.")

    question = payload.get("question")
    if question is None:
        question = payload.get("prompt")
    if not isinstance(question, str) or not question.strip():
        return _error_response("Payload must include a non-empty string 'question'.")

    token = _extract_bearer_token(context)
    try:
        return answer_question(
            question,
            bearer_token=token,
            config=cfg,
            model=model,
            mcp_client_factory=mcp_client_factory,
        )
    except ConfigError as exc:
        logger.warning(
            "entrypoint_config_error",
            extra={"error_type": type(exc).__name__},
        )
        return _error_response(str(exc))
    except Exception as exc:
        logger.error(
            "entrypoint_unhandled_error",
            extra={"error_type": type(exc).__name__},
        )
        return _error_response(
            "Assistant request failed unexpectedly. Please retry in a moment."
        )


async def serve_ui(_request: Request) -> HTMLResponse:
    """Serve the local/runtime assistant web UI at GET /."""
    html = _UI_HTML_PATH.read_text(encoding="utf-8")
    return HTMLResponse(content=html, status_code=200)


app.add_route("/", serve_ui, methods=["GET"], name="ui")


@app.entrypoint
def invoke(payload: Any, context: RequestContext | None = None) -> dict[str, Any]:
    """AgentCore Runtime HTTP invocation handler."""
    return handle_payload(payload, context)


def main() -> None:
    app.run()


if __name__ == "__main__":
    main()
