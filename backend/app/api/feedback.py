from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db, rate_limit
from app.models.core import User
from app.schemas import FeedbackHistoryItem, FeedbackHistoryOut, FeedbackOut, FeedbackRequest
from app.services.feedback import list_feedback, submit_feedback

router = APIRouter(prefix="/v1", tags=["feedback"])


@router.post("/feedback", response_model=FeedbackOut)
async def feedback(
    payload: FeedbackRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit("feedback", 20, 60)),
) -> FeedbackOut:
    return await submit_feedback(db, user, payload)


@router.get("/feedback", response_model=FeedbackHistoryOut)
async def feedback_history(
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeedbackHistoryOut:
    rows = await list_feedback(db, user, limit=limit)
    return FeedbackHistoryOut(
        items=[
            FeedbackHistoryItem(
                id=item.id,
                nudge_id=item.nudge_id,
                service_date=nudge.service_date if nudge is not None else None,
                meal_slot=nudge.meal_slot if nudge is not None else None,
                trigger_type=nudge.trigger_type if nudge is not None else None,
                response=item.response,
                reason=item.reason,
                created_at=item.created_at,
            )
            for item, nudge in rows
        ]
    )
