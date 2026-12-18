from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import nudge_to_notification
from app.core.deps import get_current_user, get_db
from app.core.errors import AppError
from app.core.time import utcnow_naive
from app.models.core import User
from app.models.nudge import Nudge
from app.models.ops import PushSubscription
from app.schemas import (
    NotificationOut,
    NotificationsOut,
    PushEndpointRequest,
    PushSubscribeOut,
    PushSubscribeRequest,
)
from app.services.events import record_event

router = APIRouter(prefix="/v1", tags=["notifications"])


@router.get("/notifications", response_model=NotificationsOut)
async def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationsOut:
    nudges = (
        await db.execute(
            select(Nudge)
            .where(Nudge.user_id == user.id, Nudge.status == "sent")
            .order_by(Nudge.sent_at.desc(), Nudge.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    unread = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Nudge)
                .where(Nudge.user_id == user.id, Nudge.status == "sent", Nudge.opened_at.is_(None))
            )
        ).scalar_one()
    )
    return NotificationsOut(
        items=[nudge_to_notification(n) for n in nudges],
        unread_count=unread,
    )


@router.post("/notifications/{nudge_id}/read", response_model=NotificationOut)
async def mark_notification_read(
    nudge_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationOut:
    nudge = await db.get(Nudge, nudge_id)
    if nudge is None or nudge.user_id != user.id or nudge.status != "sent":
        raise AppError("NOT_FOUND", "That notification doesn't exist.", 404)
    if nudge.opened_at is None:
        nudge.opened_at = utcnow_naive()
        record_event(db, "nudge_opened", user_id=user.id, props={"nudge_id": nudge.id, "via": "inbox"})
        await db.commit()
    return nudge_to_notification(nudge)


@router.post("/push/subscribe", response_model=PushSubscribeOut)
async def subscribe_push(
    payload: PushSubscribeRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PushSubscribeOut:
    if not payload.endpoint.startswith("https://"):
        raise AppError("VALIDATION_ERROR", "Push endpoint must be an HTTPS URL.", 422)
    existing = (
        await db.execute(select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint))
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            PushSubscription(
                user_id=user.id,
                endpoint=payload.endpoint,
                p256dh=payload.keys.p256dh,
                auth=payload.keys.auth,
                user_agent=(payload.user_agent or "")[:300] or None,
            )
        )
    else:
        existing.user_id = user.id
        existing.p256dh = payload.keys.p256dh
        existing.auth = payload.keys.auth
        existing.user_agent = (payload.user_agent or "")[:300] or None
    await db.commit()
    return PushSubscribeOut(subscribed=True)


@router.delete("/push/subscribe", response_model=PushSubscribeOut)
async def unsubscribe_push(
    endpoint: str | None = Query(default=None),
    payload: PushEndpointRequest | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PushSubscribeOut:
    target = (payload.endpoint if payload is not None else None) or endpoint
    if not target:
        raise AppError("VALIDATION_ERROR", "Missing push endpoint.", 422)
    await db.execute(
        delete(PushSubscription).where(
            PushSubscription.endpoint == target, PushSubscription.user_id == user.id
        )
    )
    await db.commit()
    return PushSubscribeOut(subscribed=False)
