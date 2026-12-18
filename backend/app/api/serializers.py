from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import Hostel, User
from app.models.nudge import Nudge
from app.schemas import HostelOut, NotificationOut, UserOut
from app.services.colleges import get_college


async def user_to_out(db: AsyncSession, user: User) -> UserOut:
    hostel_name: str | None = None
    if user.hostel_id:
        hostel = await db.get(Hostel, user.hostel_id)
        hostel_name = hostel.name if hostel is not None else None
    college = get_college(user.college_id)
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        college_id=user.college_id,
        college_name=college["name"] if college is not None else None,
        hostel_id=user.hostel_id,
        hostel_name=hostel_name,
        diet=user.diet,
        max_price=user.max_price,
        avoid_repeats=bool(user.avoid_repeats),
        notify_opt_in=bool(user.notify_opt_in),
        role=user.role,
        pilot_cohort=user.pilot_cohort,
        onboarded=user.onboarded_at is not None,
        onboarded_at=user.onboarded_at,
        created_at=user.created_at,
    )


def hostel_to_out(hostel: Hostel) -> HostelOut:
    return HostelOut(
        id=hostel.id,
        campus=hostel.campus,
        name=hostel.name,
        mess_close_time=hostel.mess_close_time,
    )


def nudge_to_notification(nudge: Nudge) -> NotificationOut:
    return NotificationOut(
        id=nudge.id,
        title=nudge.title,
        body=nudge.body,
        service_date=nudge.service_date,
        meal_slot=nudge.meal_slot,
        trigger_type=nudge.trigger_type,
        channel=nudge.channel,
        status=nudge.status,
        sent_at=nudge.sent_at,
        opened_at=nudge.opened_at,
        read=nudge.opened_at is not None,
    )
