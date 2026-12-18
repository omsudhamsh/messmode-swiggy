from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ops import Event


def record_event(
    db: AsyncSession,
    name: str,
    *,
    user_id: str | None = None,
    props: dict[str, Any] | None = None,
) -> Event:
    """Add an analytics event to the session. Caller commits together with the business write."""
    event = Event(user_id=user_id, name=name, props=props or {})
    db.add(event)
    return event
