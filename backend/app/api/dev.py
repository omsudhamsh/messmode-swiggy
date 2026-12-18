from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, rate_limit
from app.core.errors import AppError
from app.core.time import monday_of, today_ist
from app.models.core import User
from app.schemas import NudgeJobOut, SeedSummaryOut
from app.seed import seed_database
from app.services.nudges import run_nudge_job

router = APIRouter(prefix="/v1/dev", tags=["dev"])


def require_dev_mode(settings: Settings = Depends(get_settings)) -> None:
    if not (settings.demo_mode and settings.is_dev_auth):
        raise AppError("FORBIDDEN", "Dev tools are disabled in this environment.", 403)


@router.post("/run-nudge", response_model=NudgeJobOut)
async def dev_run_nudge(
    request: Request,
    service_date: date | None = Query(default=None, alias="date"),
    slot: str = Query(default="dinner"),
    _user: User = Depends(get_current_user),
    _dev: None = Depends(require_dev_mode),
    settings: Settings = Depends(get_settings),
    _: None = Depends(rate_limit("dev_nudge", 10, 60)),
) -> NudgeJobOut:
    return await run_nudge_job(
        request.app.state.sessionmaker,
        settings,
        service_date=service_date or today_ist(),
        meal_slot=slot,
        trigger="dev",
    )


@router.post("/reset", response_model=SeedSummaryOut)
async def dev_reset(
    request: Request,
    _user: User = Depends(get_current_user),
    _dev: None = Depends(require_dev_mode),
) -> SeedSummaryOut:
    counts = await seed_database(request.app.state.sessionmaker, reset=True)
    return SeedSummaryOut(counts=counts, week_start=monday_of(today_ist()))
