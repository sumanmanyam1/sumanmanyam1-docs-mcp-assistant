"""Self-managed JWT helpers (RS256): key pair, public JWKS and token minting.

Used by infra/app.py (JWKS for the OIDC discovery Lambda) and infra/scripts/*.sh.
The private key never goes into the CDK app; it lives in Secrets Manager.

CLI:
  python suman_jwt.py gen                       -> prints a new private key (PEM)
  python suman_jwt.py pub                       -> reads private PEM on stdin, prints public PEM
  python suman_jwt.py mint ISSUER TAGS [TTL_S]  -> reads private PEM on stdin, prints a signed token
"""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import time

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

AUDIENCE = "suman-docs"
TAG_CLAIM = "allowed_tags"


def generate_private_pem() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


def public_pem(private_pem: str) -> str:
    key = serialization.load_pem_private_key(private_pem.encode(), password=None)
    return key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()


def _b64url(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def key_id(public_pem_text: str) -> str:
    der = serialization.load_pem_public_key(public_pem_text.encode()).public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return hashlib.sha256(der).hexdigest()[:16]


def jwks(public_pem_text: str) -> dict:
    numbers = serialization.load_pem_public_key(public_pem_text.encode()).public_numbers()
    return {
        "keys": [
            {
                "kty": "RSA",
                "use": "sig",
                "alg": "RS256",
                "kid": key_id(public_pem_text),
                "n": _b64url(numbers.n),
                "e": _b64url(numbers.e),
            }
        ]
    }


def mint_token(private_pem: str, issuer: str, tags: list[str], ttl_seconds: int = 3600) -> str:
    now = int(time.time())
    claims = {
        "iss": issuer,
        "aud": AUDIENCE,
        "sub": "suman-caller",
        "client_id": "suman-caller",
        TAG_CLAIM: tags,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    headers = {"kid": key_id(public_pem(private_pem))}
    return jwt.encode(claims, private_pem, algorithm="RS256", headers=headers)


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "gen":
        sys.stdout.write(generate_private_pem())
    elif cmd == "pub":
        sys.stdout.write(public_pem(sys.stdin.read()))
    elif cmd == "mint":
        issuer = argv[2]
        tags = [t.strip() for t in argv[3].split(",") if t.strip()]
        ttl = int(argv[4]) if len(argv) > 4 else 3600
        sys.stdout.write(mint_token(sys.stdin.read(), issuer, tags, ttl))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
