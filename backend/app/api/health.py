
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_db
from app.core.time import now_ist
from app.schemas import HealthOut

router = APIRouter(tags=["health"])


def _provider_label(settings: Settings) -> str:
    return "swiggy" if settings.food_provider.lower() == "swiggy" else "mock"


@router.get("/health", response_model=HealthOut)
async def health(settings: Settings = Depends(get_settings)) -> HealthOut:
    return HealthOut(
        status="ok",
        provider=_provider_label(settings),
        build_sha=settings.app_build_sha,
        env=settings.app_env,
        time=now_ist(),
    )


@router.get("/ready", response_model=HealthOut)
async def ready(
    db: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)
) -> HealthOut:
    await db.execute(text("SELECT 1"))
    return HealthOut(
        status="ready",
        provider=_provider_label(settings),
        build_sha=settings.app_build_sha,
        env=settings.app_env,
        time=now_ist(),
    )
