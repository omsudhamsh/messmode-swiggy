from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db, rate_limit
from app.models.core import User
from app.schemas import TonightOut
from app.services.tonight import load_tonight

router = APIRouter(prefix="/v1", tags=["tonight"])


@router.get("/tonight", response_model=TonightOut)
async def tonight(
    at: str | None = Query(default=None, description="Demo-only ISO timestamp to simulate a different evening"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: None = Depends(rate_limit("tonight", 60, 60)),
) -> TonightOut:
    return await load_tonight(db, settings, user, at=at)
