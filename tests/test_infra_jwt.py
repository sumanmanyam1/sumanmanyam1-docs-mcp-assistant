"""Tests for the deploy-time JWT helpers (infra/suman_jwt.py) against the server's own verifier."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "infra"))

import suman_jwt  # noqa: E402

from common.config import ServerConfig  # noqa: E402
from server.acl import JwtTokenVerifier  # noqa: E402

ISSUER = "https://abc123.execute-api.ap-south-1.amazonaws.com"


def _server_config(public_pem: str) -> ServerConfig:
    return ServerConfig(
        corpus_dir=PROJECT_ROOT / "corpus",
        host="127.0.0.1",
        port=8000,
        mcp_path="/mcp",
        require_auth=True,
        jwt_secret=None,
        jwt_public_key=public_pem,
        jwt_issuer=ISSUER,
        jwt_audience=suman_jwt.AUDIENCE,
        jwt_algorithms=("RS256",),
        tag_claim=suman_jwt.TAG_CLAIM,
        default_public_tags=("public",),
        log_level="INFO",
    )


def test_minted_token_is_accepted_by_server_verifier_with_its_tags() -> None:
    private = suman_jwt.generate_private_pem()
    public = suman_jwt.public_pem(private)
    token = suman_jwt.mint_token(private, ISSUER, ["public", "internal"], 300)
    claims = JwtTokenVerifier(_server_config(public)).decode_token(token)
    assert claims is not None
    assert claims["allowed_tags"] == ["public", "internal"]


def test_token_signed_with_another_key_or_wrong_issuer_is_rejected() -> None:
    private = suman_jwt.generate_private_pem()
    public = suman_jwt.public_pem(private)
    verifier = JwtTokenVerifier(_server_config(public))

    other = suman_jwt.generate_private_pem()
    assert verifier.decode_token(suman_jwt.mint_token(other, ISSUER, ["internal"])) is None
    assert verifier.decode_token(suman_jwt.mint_token(private, "https://evil.example", ["internal"])) is None
    assert verifier.decode_token(suman_jwt.mint_token(private, ISSUER, ["public"], -60)) is None


def test_jwks_matches_public_key_and_kid_in_token_header() -> None:
    import jwt

    private = suman_jwt.generate_private_pem()
    public = suman_jwt.public_pem(private)
    keys = suman_jwt.jwks(public)["keys"]
    token = suman_jwt.mint_token(private, ISSUER, ["public"])
    assert keys[0]["kid"] == jwt.get_unverified_header(token)["kid"]
    assert keys[0]["alg"] == "RS256" and keys[0]["kty"] == "RSA"
    # The JWKS key verifies the token too (this is what AgentCore does).
    signing_key = jwt.PyJWK(keys[0]).key
    decoded = jwt.decode(token, signing_key, algorithms=["RS256"], audience=suman_jwt.AUDIENCE, issuer=ISSUER)
    assert decoded["sub"] == "suman-caller"


def test_public_key_from_env_with_escaped_newlines_still_verifies(monkeypatch) -> None:
    """AgentCore env vars cannot hold newlines; the stack escapes them and config restores them."""
    private_pem = suman_jwt.generate_private_pem()
    public_pem = suman_jwt.public_pem(private_pem)
    monkeypatch.setenv("JWT_PUBLIC_KEY", public_pem.strip().replace("\n", "\\n"))
    assert ServerConfig.from_env().jwt_public_key == public_pem.strip()


def test_ping_is_open_but_mcp_still_requires_token() -> None:
    """AgentCore probes GET /ping; it must answer without auth while /mcp stays protected."""
    from starlette.testclient import TestClient

    from server.app import create_http_app

    public_pem = suman_jwt.public_pem(suman_jwt.generate_private_pem())
    app = create_http_app(config=_server_config(public_pem))
    with TestClient(app) as client:
        ping = client.get("/ping")
        assert ping.status_code == 200
        assert ping.json()["status"] == "Healthy"
        assert isinstance(ping.json()["time_of_last_update"], int)
        mcp = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            headers={"accept": "application/json, text/event-stream"},
        )
        assert mcp.status_code == 401
