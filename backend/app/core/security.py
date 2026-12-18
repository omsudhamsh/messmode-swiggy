from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from cryptography.fernet import Fernet

from app.core.config import Settings
from app.core.errors import AppError

# ---------------------------------------------------------------------------
# Dev, Supabase, and Clerk token verification
# ---------------------------------------------------------------------------

def create_dev_token(settings: Settings, *, user_id: str, email: str, ttl_minutes: int | None = None) -> str:
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=ttl_minutes or settings.dev_jwt_ttl_minutes)
    payload = {
        "sub": user_id,
        "email": email,
        "aud": "authenticated",
        "role": "authenticated",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.dev_jwt_secret, algorithm="HS256")


async def decode_access_token(settings: Settings, token: str) -> dict[str, Any]:
    """Verify dev, Supabase, or Clerk sessions according to the configured rollout mode."""
    try:
        if settings.is_dev_auth:
            return jwt.decode(
                token,
                settings.dev_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
            )

        mode = settings.auth_mode.strip().lower()
        if mode not in {"supabase", "clerk", "dual"}:
            raise AppError("AUTH_MISCONFIGURED", "AUTH_MODE must be dev, supabase, clerk, or dual.", 500)
        if mode == "clerk" and not settings.clerk_issuer_url.strip():
            raise AppError("AUTH_MISCONFIGURED", "CLERK_ISSUER_URL is not configured.", 500)

        unverified = jwt.decode(
            token,
            algorithms=["HS256", "RS256"],
            options={"verify_signature": False, "verify_exp": False, "verify_aud": False},
        )
        token_issuer = str(unverified.get("iss") or "").rstrip("/")
        clerk_issuer = settings.clerk_issuer_url.strip().rstrip("/")
        is_clerk_token = bool(clerk_issuer and token_issuer == clerk_issuer)

        if mode == "clerk" and not is_clerk_token:
            raise AppError("UNAUTHENTICATED", "Invalid or missing session token.", 401)

        if mode in {"clerk", "dual"} and is_clerk_token:
            if not settings.clerk_issuer_url.strip():
                raise AppError("AUTH_MISCONFIGURED", "CLERK_ISSUER_URL is not configured.", 500)
            jwks_url = settings.clerk_jwks_url.strip() or f"{clerk_issuer}/.well-known/jwks.json"
            jwk_client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
            signing_key = await asyncio.to_thread(jwk_client.get_signing_key_from_jwt, token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=clerk_issuer,
                options={"verify_aud": False},
            )

        if settings.supabase_jwt_secret:
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=settings.supabase_jwt_aud,
            )

        # Asymmetric Supabase JWT via JWKS.
        jwks_url = settings.supabase_jwks_url.strip()
        if not jwks_url and settings.supabase_url.strip():
            jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        if not jwks_url:
            raise AppError("AUTH_MISCONFIGURED", "Supabase JWKS is not configured.", 500)
        if mode == "clerk":
            raise AppError("UNAUTHENTICATED", "Invalid or missing session token.", 401)
        jwk_client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
        signing_key = await asyncio.to_thread(jwk_client.get_signing_key_from_jwt, token)
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg", "RS256")
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=[algorithm],
            audience=settings.supabase_jwt_aud,
        )
    except AppError:
        raise
    except jwt.ExpiredSignatureError as exc:
        raise AppError("UNAUTHENTICATED", "Session expired. Sign in again.", 401) from exc
    except jwt.PyJWTError as exc:
        raise AppError("UNAUTHENTICATED", "Invalid or missing session token.", 401) from exc


def identity_provider(settings: Settings, payload: dict[str, Any]) -> str | None:
    if settings.is_dev_auth:
        return None
    issuer = str(payload.get("iss") or "").rstrip("/")
    clerk_issuer = settings.clerk_issuer_url.strip().rstrip("/")
    if (
        settings.auth_mode.strip().lower() in {"clerk", "dual"}
        and clerk_issuer
        and issuer == clerk_issuer
    ):
        return "clerk"
    return "supabase"


# ---------------------------------------------------------------------------
# PKCE helpers for Swiggy OAuth 2.1
# ---------------------------------------------------------------------------

def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def new_pkce_pair() -> tuple[str, str]:
    verifier = _b64url(secrets.token_bytes(48))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge


# ---------------------------------------------------------------------------
# Symmetric encryption for Swiggy tokens (never stored in plaintext)
# ---------------------------------------------------------------------------

def _fernet(settings: Settings) -> Fernet:
    if settings.token_encryption_key:
        key = settings.token_encryption_key.encode("utf-8")
    else:
        seed = f"{settings.dev_jwt_secret}:{settings.supabase_service_role_key}".encode()
        key = base64.urlsafe_b64encode(hashlib.sha256(seed).digest())
    try:
        return Fernet(key)
    except Exception as exc:  # pragma: no cover - misconfiguration
        raise AppError("ENCRYPTION_MISCONFIGURED", "TOKEN_ENCRYPTION_KEY must be a Fernet key.", 500) from exc


def encrypt_secret(settings: Settings, value: str) -> str:
    return _fernet(settings).encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(settings: Settings, value: str) -> str:
    return _fernet(settings).decrypt(value.encode("ascii")).decode("utf-8")
