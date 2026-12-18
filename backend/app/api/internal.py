from __future__ import annotations

import secrets
from datetime import date

from fastapi import APIRouter, Depends, Header, Query, Request

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.time import today_ist
from app.schemas import MessageOut, NudgeJobOut
from app.services.nudges import run_nudge_job

router = APIRouter(prefix="/internal", tags=["internal"])


def verify_cron_secret(
    x_cron_secret: str | None = Header(default=None, alias="X-Cron-Secret"),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.internal_cron_secret or ""
    if not x_cron_secret or not expected or not secrets.compare_digest(x_cron_secret, expected):
        raise AppError("FORBIDDEN", "Invalid cron secret.", 403)


@router.post("/jobs/nudge", response_model=NudgeJobOut)
async def trigger_nudge_job(
    request: Request,
    service_date: date | None = Query(default=None, alias="date"),
    slot: str = Query(default="dinner"),
    _: None = Depends(verify_cron_secret),
    settings: Settings = Depends(get_settings),
) -> NudgeJobOut:
    return await run_nudge_job(
        request.app.state.sessionmaker,
        settings,
        service_date=service_date or today_ist(),
        meal_slot=slot,
        trigger="cron",
    )


@router.post("/jobs/warm", response_model=MessageOut)
async def warm(
    _: None = Depends(verify_cron_secret),
) -> MessageOut:
    return MessageOut(ok=True, message="awake")
