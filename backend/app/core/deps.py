from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.ratelimit import client_key, limiter
from app.core.security import decode_access_token, identity_provider
from app.models.core import AuthIdentity, Hostel, User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    factory = request.app.state.sessionmaker
    async with factory() as session:
        session.info["session_factory"] = factory
        try:
            yield session
        finally:
            await session.close()


async def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User | None:
    if credentials is None or not credentials.credentials:
        return None
    try:
        payload = await decode_access_token(settings, credentials.credentials)
    except AppError:
        return None
    return await _resolve_user(db, settings, payload)


async def _resolve_user(db: AsyncSession, settings: Settings, payload: dict) -> User | None:
    user_id = str(payload.get("sub") or "")
    email = str(payload.get("email") or "").strip().lower()
    user: User | None = None
    provider = identity_provider(settings, payload)
    if user_id and provider:
        identity = (
            await db.execute(
                select(AuthIdentity).where(
                    AuthIdentity.provider == provider,
                    AuthIdentity.subject == user_id,
                )
            )
        ).scalar_one_or_none()
        if identity is not None:
            user = await db.get(User, identity.user_id)
    if user is None and user_id:
        user = await db.get(User, user_id)
    if user is None and email:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    return user


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    if credentials is None or not credentials.credentials:
        raise AppError("UNAUTHENTICATED", "Sign in to continue.", 401)
    payload = await decode_access_token(settings, credentials.credentials)
    user = await _resolve_user(db, settings, payload)
    if user is None:
        raise AppError("UNAUTHENTICATED", "Your session is for an account that no longer exists. Sign in again.", 401)
    request.state.user_id = user.id
    return user


def require_roles(*roles: str) -> Callable[..., User]:
    async def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise AppError("FORBIDDEN", "You don't have access to this area.", 403)
        return user

    return _dependency


require_rep = require_roles("rep", "admin")
require_admin = require_roles("admin")


async def get_user_hostel(db: AsyncSession, user: User) -> Hostel | None:
    if not user.hostel_id:
        return None
    return await db.get(Hostel, user.hostel_id)


def rate_limit(scope: str, limit: int, window_seconds: int) -> Callable[..., None]:
    """Dependency factory. The key is chosen per scope so auth limits use the client IP
    while order limits are keyed per authenticated user when the route provides one."""

    async def _dependency(
        request: Request,
        user: User | None = Depends(get_optional_user),
        settings: Settings = Depends(get_settings),
    ) -> None:
        if not settings.rate_limit_enabled or settings.app_env == "test":
            return
        key = f"{scope}:{user.id}" if user is not None else client_key(request, scope)
        limiter.check(key, limit, window_seconds)

    return _dependency
