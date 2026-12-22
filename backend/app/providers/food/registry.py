from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.ops import SwiggyLink
from app.providers.food.base import FoodProvider
from app.providers.food.mock import MockFoodProvider
from app.providers.food.swiggy import SwiggyFoodProvider


async def has_active_swiggy_link(db: AsyncSession, user_id: str) -> bool:
    row = (
        await db.execute(select(SwiggyLink.id, SwiggyLink.status).where(SwiggyLink.user_id == user_id))
    ).first()
    return bool(row and row[1] == "active")


async def desired_provider_name(db: AsyncSession, settings: Settings, user: Any) -> str:
    """Per-user selection.

    `auto` (default) and `swiggy` use the live MCP provider for users with an active Swiggy
    link; unlinked users stay on the mock catalogue. `mock` is the explicit demo override.
    """
    mode = settings.food_provider.strip().lower()
    if mode == "mock":
        return "mock"
    if await has_active_swiggy_link(db, user.id):
        return "swiggy"
    return "mock"


def build_provider(name: str, settings: Settings, session_factory: Any) -> FoodProvider:
    if name == "swiggy":
        return SwiggyFoodProvider(settings, session_factory)
    return MockFoodProvider()
