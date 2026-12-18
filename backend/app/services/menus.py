from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import monday_of, today_ist
from app.models.core import Dish, User, UserDislike
from app.models.menu import Menu, MenuItem
from app.schemas import MenuDayOut, MenuItemOut, MenuWeekOut

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


async def get_published_menu(db: AsyncSession, hostel_id: str, service_date: date) -> Menu | None:
    week_start = monday_of(service_date)
    return (
        await db.execute(
            select(Menu).where(
                Menu.hostel_id == hostel_id,
                Menu.week_start == week_start,
                Menu.status == "published",
            )
        )
    ).scalar_one_or_none()


async def find_current_menu(
    db: AsyncSession, hostel_id: str, week_start: date | None = None
) -> Menu | None:
    """Week containing today (or the requested week); falls back to the latest published menu."""
    if week_start is not None:
        return (
            await db.execute(
                select(Menu).where(
                    Menu.hostel_id == hostel_id,
                    Menu.week_start == week_start,
                    Menu.status == "published",
                )
            )
        ).scalar_one_or_none()
    menu = await get_published_menu(db, hostel_id, today_ist())
    if menu is not None:
        return menu
    return (
        await db.execute(
            select(Menu)
            .where(Menu.hostel_id == hostel_id, Menu.status == "published")
            .order_by(Menu.week_start.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def dinner_items_with_dishes(
    db: AsyncSession, menu_id: str, service_date: date
) -> list[tuple[MenuItem, Dish | None]]:
    rows = (
        await db.execute(
            select(MenuItem, Dish)
            .outerjoin(Dish, MenuItem.dish_id == Dish.id)
            .where(MenuItem.menu_id == menu_id, MenuItem.service_date == service_date, MenuItem.meal_slot == "dinner")
            .order_by(MenuItem.position.asc(), MenuItem.created_at.asc())
        )
    ).all()
    return [(row[0], row[1]) for row in rows]


async def week_dinner_counts(db: AsyncSession, menu_id: str) -> dict[str, int]:
    """How many distinct dinner services this week include each mapped dish."""
    rows = (
        await db.execute(
            select(MenuItem.dish_id, func.count(func.distinct(MenuItem.service_date)))
            .where(MenuItem.menu_id == menu_id, MenuItem.meal_slot == "dinner", MenuItem.dish_id.is_not(None))
            .group_by(MenuItem.dish_id)
        )
    ).all()
    return {str(dish_id): int(count) for dish_id, count in rows if dish_id}


async def user_dislike_weights(db: AsyncSession, user_id: str) -> dict[str, float]:
    rows = (
        await db.execute(select(UserDislike.dish_id, UserDislike.weight).where(UserDislike.user_id == user_id))
    ).all()
    return {str(dish_id): float(weight) for dish_id, weight in rows}


async def serialize_menu_week(db: AsyncSession, menu: Menu, user: User) -> MenuWeekOut:
    rows = (
        await db.execute(
            select(MenuItem, Dish)
            .outerjoin(Dish, MenuItem.dish_id == Dish.id)
            .where(MenuItem.menu_id == menu.id)
            .order_by(MenuItem.service_date.asc(), MenuItem.position.asc(), MenuItem.created_at.asc())
        )
    ).all()
    disliked_ids = set((await user_dislike_weights(db, user.id)).keys())

    days: list[MenuDayOut] = []
    for offset in range(7):
        day = menu.week_start + timedelta(days=offset)
        lunch: list[MenuItemOut] = []
        dinner: list[MenuItemOut] = []
        for item, dish in rows:
            if item.service_date != day:
                continue
            slot = "lunch" if item.meal_slot == "lunch" else "dinner"
            out = MenuItemOut(
                id=item.id,
                service_date=item.service_date,
                meal_slot=item.meal_slot,
                dish_id=item.dish_id,
                dish_name=dish.canonical_name if dish else None,
                raw_text=item.raw_text,
                confidence=item.confidence,
                position=item.position,
                disliked=bool(item.dish_id and item.dish_id in disliked_ids),
            )
            (lunch if slot == "lunch" else dinner).append(out)
        order = {"lunch": 0, "dinner": 1}
        lunch.sort(key=lambda i: (i.position, i.raw_text))
        dinner.sort(key=lambda i: (order.get(i.meal_slot, 1), i.position, i.raw_text))
        days.append(
            MenuDayOut(
                date=day,
                weekday=WEEKDAY_NAMES[day.weekday()],
                lunch=lunch,
                dinner=dinner,
            )
        )
    return MenuWeekOut(
        menu_id=menu.id,
        hostel_id=menu.hostel_id,
        week_start=menu.week_start,
        status=menu.status,
        published_at=menu.published_at,
        days=days,
    )


def dish_to_dict(dish: Any) -> dict[str, Any]:
    return {
        "id": dish.id,
        "canonical_name": dish.canonical_name,
        "category": dish.category,
        "aliases": list(dish.aliases or []),
        "is_default_trigger": dish.is_default_trigger,
    }
