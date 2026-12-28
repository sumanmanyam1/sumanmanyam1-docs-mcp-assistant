"""Server-side authentication and tag-based visibility access control (R4 / ADR-001)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import jwt
from jwt import PyJWTError
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier

from common.config import ServerConfig


@dataclass(frozen=True)
class CallerContext:
    """Resolved server-side caller identity and allowed visibility tags."""

    caller_id: str
    allowed_tags: frozenset[str]
    authenticated: bool


def extract_tags_from_claims(
    claims: Mapping[str, Any],
    *,
    tag_claim: str = "allowed_tags",
    fallback_tags: tuple[str, ...] = ("public",),
) -> frozenset[str]:
    """Extract allowed document tags from verified JWT claims."""
    raw = claims.get(tag_claim)
    if isinstance(raw, str):
        tags = {t.strip().lower() for t in raw.split(",") if t.strip()}
    elif isinstance(raw, (list, tuple, set)):
        tags = {str(t).strip().lower() for t in raw if str(t).strip()}
    else:
        tags = set()
    if not tags:
        tags = {t.lower() for t in fallback_tags}
    return frozenset(tags)


class JwtTokenVerifier(TokenVerifier):
    """MCP TokenVerifier validating HMAC/RSA JWT bearer tokens from env config."""

    def __init__(self, config: ServerConfig) -> None:
        self._config = config

    def decode_token(self, token: str) -> dict[str, Any] | None:
        """Verify and decode a JWT bearer token; return claims or None if invalid."""
        key = self._config.jwt_public_key or self._config.jwt_secret
        if not key:
            return None
        # Algorithm-confusion guard: a public key may only verify asymmetric
        # algorithms, and a shared secret may only verify HMAC algorithms.
        use_hmac = not self._config.jwt_public_key
        algorithms = [
            a
            for a in self._config.jwt_algorithms
            if a.upper().startswith("HS") == use_hmac and a.lower() != "none"
        ]
        if not algorithms:
            return None
        options = {
            "verify_aud": bool(self._config.jwt_audience),
            "verify_iss": bool(self._config.jwt_issuer),
        }
        try:
            claims = jwt.decode(
                token,
                key=key,
                algorithms=algorithms,
                audience=self._config.jwt_audience,
                issuer=self._config.jwt_issuer,
                options=options,
            )
            return claims if isinstance(claims, dict) else None
        except (PyJWTError, ValueError, TypeError):
            return None

    async def verify_token(self, token: str) -> AccessToken | None:
        claims = self.decode_token(token)
        if claims is None:
            return None
        sub = str(claims.get("sub") or claims.get("client_id") or "anonymous")
        tags = sorted(
            extract_tags_from_claims(
                claims,
                tag_claim=self._config.tag_claim,
                fallback_tags=self._config.default_public_tags,
            )
        )
        scopes = claims.get("scope", "").split() if isinstance(claims.get("scope"), str) else []
        exp = claims.get("exp")
        return AccessToken(
            token=token,
            client_id=sub,
            scopes=scopes,
            expires_at=int(exp) if isinstance(exp, (int, float)) else None,
            subject=sub,
            claims={**claims, self._config.tag_claim: tags},
        )


def resolve_caller_context(
    config: ServerConfig,
    headers: Mapping[str, str] | None = None,
    explicit_caller: CallerContext | None = None,
) -> CallerContext:
    """Resolve caller identity and tag set strictly server-side.

    Order of precedence:
    1. Explicit CallerContext (used by direct unit tests).
    2. Verified MCP AccessToken from AuthContextMiddleware (`get_access_token()`).
    3. Verified Bearer token in HTTP `Authorization` header (when HTTP middleware is bypassed).
    4. Least-privilege public fallback (`default_public_tags`) for local/stdio dev.
    """
    if explicit_caller is not None:
        return explicit_caller

    access_token = get_access_token()
    if access_token is not None:
        claims = access_token.claims or {}
        tags = extract_tags_from_claims(
            claims,
            tag_claim=config.tag_claim,
            fallback_tags=config.default_public_tags,
        )
        caller_id = access_token.subject or access_token.client_id or "authenticated"
        return CallerContext(
            caller_id=caller_id,
            allowed_tags=tags,
            authenticated=True,
        )

    if headers:
        auth_val = headers.get("authorization") or headers.get("Authorization") or ""
        if auth_val.lower().startswith("bearer "):
            raw_token = auth_val[7:].strip()
            verifier = JwtTokenVerifier(config)
            claims = verifier.decode_token(raw_token)
            if claims is not None:
                tags = extract_tags_from_claims(
                    claims,
                    tag_claim=config.tag_claim,
                    fallback_tags=config.default_public_tags,
                )
                caller_id = str(claims.get("sub") or claims.get("client_id") or "authenticated")
                return CallerContext(
                    caller_id=caller_id,
                    allowed_tags=tags,
                    authenticated=True,
                )

    return CallerContext(
        caller_id="local-public",
        allowed_tags=frozenset(t.lower() for t in config.default_public_tags),
        authenticated=False,
    )
