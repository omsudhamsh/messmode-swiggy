from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db
from app.core.errors import AppError
from app.core.time import monday_of
from app.models.core import Hostel, User
from app.schemas import MenuWeekOut
from app.services.menus import find_current_menu, serialize_menu_week

router = APIRouter(prefix="/v1", tags=["menus"])


@router.get("/menus/current", response_model=MenuWeekOut)
async def current_menu(
    hostel_id: str | None = Query(default=None),
    week_start: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MenuWeekOut:
    target = hostel_id or user.hostel_id
    if not target:
        raise AppError("NOT_FOUND", "Pick a hostel to see the menu.", 404)
    hostel = await db.get(Hostel, target)
    if hostel is None:
        raise AppError("NOT_FOUND", "That hostel doesn't exist.", 404)
    normalized_week = monday_of(week_start) if week_start is not None else None
    menu = await find_current_menu(db, target, normalized_week)
    if menu is None:
        raise AppError("MENU_NOT_PUBLISHED", "The menu isn't up yet. We'll check again at 5 PM.", 404)
    return await serialize_menu_week(db, menu, user)
