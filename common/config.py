"""Environment-driven configuration loader and system-wide hard caps.

Model IDs and AWS regions are never hard-coded in source code (ADR-005 / X1);
they must be provided via environment variables when invoking Bedrock.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    """Raised when required environment configuration is missing or invalid."""


# System-wide hard caps (R6.2 / S3)
MAX_MODEL_CALLS: int = 6
MAX_TOOL_CALLS: int = 8
MAX_SEARCH_RESULTS: int = 10
MAX_READ_CHARS: int = 4000
MAX_QUESTION_CHARS: int = 1500
MAX_REQUEST_SECONDS: float = 90.0

# Contract version for MCP tool schemas (NFR-2)
SCHEMA_VERSION: str = "1.0.0"

DEFAULT_CORPUS_DIR = Path(__file__).resolve().parent.parent / "corpus"


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"Environment variable {name} must be an integer, got {raw!r}") from exc


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"Environment variable {name} must be a float, got {raw!r}") from exc


@dataclass(frozen=True)
class ModelConfig:
    """Configuration for the Bedrock model; never uses hard-coded defaults."""

    model_id: str
    region: str

    @classmethod
    def from_env(cls) -> "ModelConfig":
        """Load MODEL_ID and AWS_REGION (or AWS_DEFAULT_REGION) from environment."""
        model_id = (os.environ.get("MODEL_ID") or "").strip()
        region = (
            os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or ""
        ).strip()
        missing = []
        if not model_id:
            missing.append("MODEL_ID")
        if not region:
            missing.append("AWS_REGION")
        if missing:
            raise ConfigError(
                f"Missing required environment variable(s): {', '.join(missing)}"
            )
        return cls(model_id=model_id, region=region)


@dataclass(frozen=True)
class ServerConfig:
    """Configuration for the MCP docs server."""

    corpus_dir: Path
    host: str
    port: int
    mcp_path: str
    require_auth: bool
    jwt_secret: str | None
    jwt_public_key: str | None
    jwt_issuer: str | None
    jwt_audience: str | None
    jwt_algorithms: tuple[str, ...]
    tag_claim: str
    default_public_tags: tuple[str, ...]
    log_level: str

    @classmethod
    def from_env(cls) -> "ServerConfig":
        """Load MCP server settings from environment variables."""
        corpus_raw = os.environ.get("CORPUS_DIR", "").strip()
        corpus_dir = Path(corpus_raw) if corpus_raw else DEFAULT_CORPUS_DIR
        algs_raw = os.environ.get("JWT_ALGORITHMS", "HS256,RS256").strip()
        algs = tuple(a.strip() for a in algs_raw.split(",") if a.strip()) or ("HS256",)
        require_auth = os.environ.get("MCP_REQUIRE_AUTH", "false").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        default_tags_raw = os.environ.get("DEFAULT_PUBLIC_TAGS", "public").strip()
        default_tags = tuple(t.strip() for t in default_tags_raw.split(",") if t.strip())
        return cls(
            corpus_dir=corpus_dir,
            host=os.environ.get("MCP_HOST", "0.0.0.0").strip(),
            port=_int_env("MCP_PORT", 8000),
            mcp_path=os.environ.get("MCP_PATH", "/mcp").strip(),
            require_auth=require_auth,
            jwt_secret=os.environ.get("JWT_SECRET") or None,
            # AgentCore env values cannot hold newlines, so the PEM arrives with literal "\n".
            jwt_public_key=(os.environ.get("JWT_PUBLIC_KEY") or "").replace("\\n", "\n") or None,
            jwt_issuer=os.environ.get("JWT_ISSUER") or None,
            jwt_audience=os.environ.get("JWT_AUDIENCE") or None,
            jwt_algorithms=algs,
            tag_claim=os.environ.get("JWT_TAG_CLAIM", "allowed_tags").strip(),
            default_public_tags=default_tags or ("public",),
            log_level=os.environ.get("LOG_LEVEL", "INFO").strip().upper(),
        )


@dataclass(frozen=True)
class AssistantConfig:
    """Configuration for the documentation assistant agent."""

    mcp_server_url: str
    mcp_bearer_token: str | None
    max_model_calls: int
    max_tool_calls: int
    max_question_chars: int
    max_read_chars: int
    max_request_seconds: float
    log_level: str

    @classmethod
    def from_env(cls) -> "AssistantConfig":
        """Load assistant runtime settings from environment variables."""
        return cls(
            mcp_server_url=os.environ.get(
                "MCP_SERVER_URL", "http://127.0.0.1:8000/mcp"
            ).strip(),
            mcp_bearer_token=os.environ.get("MCP_BEARER_TOKEN") or None,
            max_model_calls=min(
                _int_env("MAX_MODEL_CALLS", MAX_MODEL_CALLS), MAX_MODEL_CALLS
            ),
            max_tool_calls=min(
                _int_env("MAX_TOOL_CALLS", MAX_TOOL_CALLS), MAX_TOOL_CALLS
            ),
            max_question_chars=min(
                _int_env("MAX_QUESTION_CHARS", MAX_QUESTION_CHARS), MAX_QUESTION_CHARS
            ),
            max_read_chars=min(
                _int_env("MAX_READ_CHARS", MAX_READ_CHARS), MAX_READ_CHARS
            ),
            max_request_seconds=min(
                _float_env("MAX_REQUEST_SECONDS", MAX_REQUEST_SECONDS),
                MAX_REQUEST_SECONDS,
            ),
            log_level=os.environ.get("LOG_LEVEL", "INFO").strip().upper(),
        )
