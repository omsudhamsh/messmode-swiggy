from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import Settings
from app.core.security import decode_access_token


def test_dual_mode_accepts_legacy_supabase_jwt() -> None:
    settings = Settings(
        _env_file=None,
        auth_mode="dual",
        supabase_jwt_secret="legacy-test-secret-with-at-least-32-bytes",
        supabase_jwt_aud="authenticated",
    )
    token = jwt.encode(
        {
            "sub": "legacy-user",
            "email": "student@cmr.edu.in",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        settings.supabase_jwt_secret,
        algorithm="HS256",
    )

    decoded = asyncio.run(decode_access_token(settings, token))
    assert decoded["sub"] == "legacy-user"


def test_dual_mode_verifies_clerk_jwt_against_configured_issuer(monkeypatch) -> None:
    issuer = "https://messmode.clerk.accounts.dev"
    settings = Settings(
        _env_file=None,
        auth_mode="dual",
        clerk_issuer_url=issuer,
    )
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class SigningKey:
        key = private_key.public_key()

    class JwkClient:
        def __init__(self, _url: str, **_kwargs: object) -> None:
            pass

        def get_signing_key_from_jwt(self, _token: str) -> SigningKey:
            return SigningKey()

    monkeypatch.setattr("app.core.security.jwt.PyJWKClient", JwkClient)
    token = jwt.encode(
        {
            "sub": "clerk-user",
            "iss": issuer,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        private_key,
        algorithm="RS256",
    )

    decoded = asyncio.run(decode_access_token(settings, token))
    assert decoded["sub"] == "clerk-user"
