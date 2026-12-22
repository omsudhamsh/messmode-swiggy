from __future__ import annotations

import secrets

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.core import Hostel, User
from app.services.colleges import get_college

AVAILABLE_CLOSE_TIMES = ("21:00", "22:00", "22:30")


async def create_hostel(db: AsyncSession, user: User, name: str) -> Hostel:
    college_id = user.college_id
    if not college_id:
        raise AppError("VALIDATION_ERROR", "Choose your college before adding a hostel.", 422)

    college = get_college(college_id)
    if college is None:
        raise AppError("VALIDATION_ERROR", "Choose a college from the directory.", 422)

    normalized_name = " ".join(name.split())
    existing = (
        await db.execute(
            select(Hostel).where(
                Hostel.college_id == college_id,
                func.lower(Hostel.name) == normalized_name.casefold(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    hostel = Hostel(
        college_id=college_id,
        campus=college["name"][:120],
        name=normalized_name,
        mess_close_time=secrets.choice(AVAILABLE_CLOSE_TIMES),
    )
    db.add(hostel)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        existing = (
            await db.execute(
                select(Hostel).where(
                    Hostel.college_id == college_id,
                    func.lower(Hostel.name) == normalized_name.casefold(),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        raise
    return hostel
