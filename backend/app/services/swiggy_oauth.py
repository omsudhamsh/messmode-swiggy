from __future__ import annotations

import logging
import secrets
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import decrypt_secret, encrypt_secret, new_pkce_pair
from app.core.time import utcnow_naive
from app.models.core import User
from app.models.ops import OAuthState, SwiggyLink

logger = logging.getLogger(__name__)

# DCR client ids are cached per process; set SWIGGY_CLIENT_ID in production to pin one.
_CLIENT_ID_CACHE: dict[tuple[str, str], str] = {}


def _oauth_base(settings: Settings) -> str:
    return settings.swiggy_oauth_base.rstrip("/")


def _web_origin(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return None
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return None
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}"


def _allowed_web_origins(settings: Settings) -> set[str]:
    candidates = [settings.web_base_url, *settings.cors_origin_list]
    return {origin for item in candidates if (origin := _web_origin(item))}


def safe_web_origin(settings: Settings, value: str | None) -> str | None:
    """Return a normalized origin only when it is an allowed frontend origin."""
    origin = _web_origin(value)
    return origin if origin in _allowed_web_origins(settings) else None


def _safe_return_to(return_to: str | None) -> str:
    if not return_to or not return_to.startswith("/") or return_to.startswith("//"):
        return "/profile"
    return return_to[:120]


async def ensure_client_id(settings: Settings, *, force: bool = False) -> str:
    """Return a DCR client id, registering this deployment once if needed."""
    if settings.swiggy_client_id:
        return settings.swiggy_client_id
    cache_key = (_oauth_base(settings), settings.swiggy_redirect_uri)
    if not force and cache_key in _CLIENT_ID_CACHE:
        return _CLIENT_ID_CACHE[cache_key]

    body = {
        "client_name": "Mess Mode (CMRCET)",
        "redirect_uris": [settings.swiggy_redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
        "scope": settings.swiggy_scope,
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(f"{_oauth_base(settings)}/auth/register", json=body)
        if resp.status_code not in (200, 201):
            raise AppError(
                "SWIGGY_OAUTH_ERROR",
                f"Swiggy client registration failed ({resp.status_code}).",
                502,
                retryable=True,
            )
        data = resp.json()
        client_id = str(data.get("client_id") or "").strip()
        if not client_id:
            raise AppError("SWIGGY_OAUTH_ERROR", "Swiggy client registration returned no client_id.", 502)
    except AppError:
        raise
    except httpx.HTTPError as exc:
        raise AppError("SWIGGY_OAUTH_ERROR", "Couldn't reach Swiggy sign-in. Try again.", 502, retryable=True) from exc
    _CLIENT_ID_CACHE[cache_key] = client_id
    return client_id


async def start_swiggy_link(
    db: AsyncSession,
    settings: Settings,
    user: User,
    return_to: str | None = "/profile",
    origin: str | None = None,
) -> str:
    client_id = await ensure_client_id(settings)
    verifier, challenge = new_pkce_pair()
    state = secrets.token_urlsafe(32)
    db.add(
        OAuthState(
            state=state,
            user_id=user.id,
            verifier_enc=encrypt_secret(settings, verifier),
            return_to=_safe_return_to(return_to),
            return_origin=safe_web_origin(settings, origin),
            expires_at=utcnow_naive() + timedelta(minutes=10),
        )
    )
    await db.commit()
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": settings.swiggy_redirect_uri,
        "scope": settings.swiggy_scope,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return f"{_oauth_base(settings)}/auth/authorize?{urlencode(params)}"


async def _token_request(settings: Settings, form: dict[str, str]) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{_oauth_base(settings)}/auth/token",
                data=form,
                headers={"Accept": "application/json"},
            )
    except httpx.HTTPError as exc:
        raise AppError("SWIGGY_OAUTH_ERROR", "Couldn't reach Swiggy token service.", 502, retryable=True) from exc
    if resp.status_code != 200:
        raise AppError("SWIGGY_AUTH_EXPIRED", f"Swiggy token exchange failed ({resp.status_code}).", 401)
    try:
        return resp.json()
    except ValueError as exc:
        raise AppError("SWIGGY_AUTH_EXPIRED", "Swiggy returned an unreadable token response.", 401) from exc


def _expiry_from_token(data: dict[str, Any]) -> Any:
    expires_in = data.get("expires_in")
    try:
        seconds = int(expires_in)
    except (TypeError, ValueError):
        seconds = 5 * 24 * 3600  # access tokens live 5 days
    return utcnow_naive() + timedelta(seconds=max(60, seconds))


async def handle_swiggy_callback(
    db: AsyncSession, settings: Settings, *, code: str | None, state: str | None, error: str | None = None
) -> tuple[bool, str, str | None]:
    """Finish OAuth: exchange code, encrypt tokens, upsert the link.

    Returns (ok, return_to, return_origin). The origin is optional and only set when the
    frontend started the flow from a configured CORS/web origin.
    """
    if not state:
        return False, "/profile", None
    oauth_state = await db.get(OAuthState, state)
    if oauth_state is None:
        return False, "/profile", None
    return_to = oauth_state.return_to or "/profile"
    return_origin = oauth_state.return_origin
    user_id = oauth_state.user_id
    verifier_enc = oauth_state.verifier_enc
    expired = oauth_state.expires_at < utcnow_naive()
    await db.delete(oauth_state)
    await db.commit()

    if error or expired or not code:
        return False, return_to, return_origin

    try:
        client_id = await ensure_client_id(settings)
        verifier = decrypt_secret(settings, verifier_enc)
        data = await _token_request(
            settings,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.swiggy_redirect_uri,
                "client_id": client_id,
                "code_verifier": verifier,
            },
        )
        access_token = str(data.get("access_token") or "")
        refresh_token = str(data.get("refresh_token") or "")
        if not access_token or not refresh_token:
            raise AppError("SWIGGY_AUTH_EXPIRED", "Swiggy did not return a usable token pair.", 401)
    except AppError as exc:
        logger.warning("Swiggy callback exchange failed: %s", exc.code)
        return False, return_to, return_origin

    link = (await db.execute(select(SwiggyLink).where(SwiggyLink.user_id == user_id))).scalar_one_or_none()
    values = dict(
        access_token_enc=encrypt_secret(settings, access_token),
        refresh_token_enc=encrypt_secret(settings, refresh_token),
        expires_at=_expiry_from_token(data),
        scope=str(data.get("scope") or settings.swiggy_scope)[:120],
        status="active",
    )
    if link is None:
        link = SwiggyLink(user_id=user_id, **values)
        db.add(link)
    else:
        for key, value in values.items():
            setattr(link, key, value)
    await db.commit()
    return True, return_to, return_origin


async def _refresh_link(db: AsyncSession, settings: Settings, link: SwiggyLink) -> str:
    client_id = await ensure_client_id(settings)
    refresh_token = decrypt_secret(settings, link.refresh_token_enc)
    try:
        data = await _token_request(
            settings,
            {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
            },
        )
        access_token = str(data.get("access_token") or "")
        new_refresh = str(data.get("refresh_token") or refresh_token)
        if not access_token:
            raise AppError("SWIGGY_AUTH_EXPIRED", "Swiggy refresh returned no access token.", 401)
    except AppError:
        link.status = "expired"
        await db.commit()
        raise

    link.access_token_enc = encrypt_secret(settings, access_token)
    link.refresh_token_enc = encrypt_secret(settings, new_refresh)
    link.expires_at = _expiry_from_token(data)
    if data.get("scope"):
        link.scope = str(data["scope"])[:120]
    link.status = "active"
    await db.commit()
    return access_token


async def get_valid_access_token(
    session_factory: Any, settings: Settings, user_id: str, *, force_refresh: bool = False
) -> str:
    """Return a decrypted access token, refreshing (and rotating) it when close to expiry."""
    async with session_factory() as db:
        link = (await db.execute(select(SwiggyLink).where(SwiggyLink.user_id == user_id))).scalar_one_or_none()
        if link is None or link.status != "active":
            raise AppError("SWIGGY_NOT_LINKED", "Connect Swiggy to order with real checkout.", 409)
        if not force_refresh and link.expires_at > utcnow_naive() + timedelta(minutes=5):
            return decrypt_secret(settings, link.access_token_enc)
        return await _refresh_link(db, settings, link)


async def unlink_swiggy(db: AsyncSession, user_id: str) -> None:
    await db.execute(delete(SwiggyLink).where(SwiggyLink.user_id == user_id))
    await db.execute(delete(OAuthState).where(OAuthState.user_id == user_id))
    await db.commit()


async def link_status(db: AsyncSession, settings: Settings, user_id: str) -> dict[str, Any]:
    link = (await db.execute(select(SwiggyLink).where(SwiggyLink.user_id == user_id))).scalar_one_or_none()
    configured = bool(settings.swiggy_client_id.strip() or settings.swiggy_oauth_base.strip())
    if link is None:
        return {"linked": False, "status": None, "expires_at": None, "oauth_configured": configured}
    return {
        "linked": link.status == "active",
        "status": link.status,
        "expires_at": link.expires_at,
        "oauth_configured": configured,
    }
