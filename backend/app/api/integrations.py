from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db
from app.core.errors import AppError
from app.models.core import User
from app.schemas import MessageOut, SwiggyStartOut, SwiggyStatusOut
from app.services.swiggy_oauth import (
    handle_swiggy_callback,
    link_status,
    safe_web_origin,
    start_swiggy_link,
    unlink_swiggy,
)

router = APIRouter(prefix="/v1/integrations", tags=["integrations"])


def _with_param(url: str, key: str, value: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query[key] = value
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


@router.get("/swiggy/status", response_model=SwiggyStatusOut)
async def swiggy_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SwiggyStatusOut:
    return SwiggyStatusOut(**await link_status(db, settings, user.id))


@router.get("/swiggy/start", response_model=SwiggyStartOut)
async def swiggy_start(
    request: Request,
    return_to: str = Query(default="/profile", max_length=120),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SwiggyStartOut:
    authorize_url = await start_swiggy_link(
        db, settings, user, return_to, origin=request.headers.get("origin")
    )
    return SwiggyStartOut(authorize_url=authorize_url)


@router.get("/swiggy/callback")
async def swiggy_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    try:
        ok, return_to, return_origin = await handle_swiggy_callback(
            db, settings, code=code, state=state, error=error
        )
    except AppError:
        ok, return_to, return_origin = False, "/profile", None
    web_origin = safe_web_origin(settings, return_origin) or settings.web_base_url.rstrip("/")
    destination = web_origin + (return_to if return_to.startswith("/") else "/profile")
    destination = _with_param(destination, "swiggy", "linked" if ok else "error")
    return RedirectResponse(url=destination, status_code=302)


@router.delete("/swiggy", response_model=MessageOut)
async def swiggy_unlink(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> MessageOut:
    await unlink_swiggy(db, user.id)
    return MessageOut(ok=True, message="Swiggy disconnected. Demo menu stays available.")
