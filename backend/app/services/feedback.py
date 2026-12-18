from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.core import Dish, User, UserDislike
from app.models.nudge import Nudge
from app.models.order import Feedback
from app.schemas import FeedbackOut, FeedbackRequest
from app.services.events import record_event

SKIP_WEIGHT_STEP = 0.5
SKIP_WEIGHT_CAP = 2.0
ATE_WEIGHT_STEP = 0.25
NEW_DISLIKE_WEIGHT = 0.5

MESSAGES = {
    "skipped": "Noted. We'll keep that in mind for next time.",
    "ate_mess": "Noted — we'll be more careful with that dish.",
    "ordered": "Enjoy your meal!",
    "other": "Thanks for telling us.",
}


async def submit_feedback(db: AsyncSession, user: User, payload: FeedbackRequest) -> FeedbackOut:
    nudge: Nudge | None = None
    if payload.nudge_id:
        nudge = await db.get(Nudge, payload.nudge_id)
        if nudge is None or nudge.user_id != user.id:
            raise AppError("NOT_FOUND", "That nudge no longer exists.", 404)
    else:
        nudge = (
            await db.execute(
                select(Nudge)
                .where(Nudge.user_id == user.id, Nudge.status == "sent")
                .order_by(Nudge.service_date.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    if nudge is not None:
        existing = (
            await db.execute(
                select(Feedback).where(Feedback.user_id == user.id, Feedback.nudge_id == nudge.id)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return FeedbackOut(
                feedback_id=existing.id,
                nudge_id=nudge.id,
                response=existing.response,
                weights_updated=0,
                message="Already noted — thanks!",
            )

    weights_updated = 0
    if nudge is not None and payload.response in ("skipped", "ate_mess"):
        dish_ids = [d for d in (nudge.trigger_dish_ids or []) if isinstance(d, str)]
        for dish_id in dict.fromkeys(dish_ids):
            row = (
                await db.execute(
                    select(UserDislike).where(UserDislike.user_id == user.id, UserDislike.dish_id == dish_id)
                )
            ).scalar_one_or_none()
            if payload.response == "skipped":
                if row is not None:
                    row.weight = min(SKIP_WEIGHT_CAP, float(row.weight) + SKIP_WEIGHT_STEP)
                    weights_updated += 1
                elif await db.get(Dish, dish_id) is not None:
                    db.add(
                        UserDislike(
                            user_id=user.id,
                            dish_id=dish_id,
                            weight=NEW_DISLIKE_WEIGHT,
                            source="feedback_skip",
                        )
                    )
                    weights_updated += 1
            elif row is not None and float(row.weight) > 0:
                row.weight = max(0.0, float(row.weight) - ATE_WEIGHT_STEP)
                weights_updated += 1

    feedback = Feedback(
        user_id=user.id,
        nudge_id=nudge.id if nudge is not None else None,
        response=payload.response,
        reason=(payload.reason or "").strip()[:255] or None,
    )
    db.add(feedback)
    await db.flush()
    record_event(
        db,
        "feedback_submitted",
        user_id=user.id,
        props={"feedback_id": feedback.id, "nudge_id": feedback.nudge_id, "response": payload.response},
    )
    await db.commit()
    return FeedbackOut(
        feedback_id=feedback.id,
        nudge_id=feedback.nudge_id,
        response=feedback.response,
        weights_updated=weights_updated,
        message=MESSAGES[payload.response],
    )


async def list_feedback(db: AsyncSession, user: User, *, limit: int = 50) -> list[tuple[Feedback, Nudge | None]]:
    """Most recent feedback for one user, newest first, joined with its nudge for context."""
    rows = (
        await db.execute(
            select(Feedback, Nudge)
            .outerjoin(Nudge, Feedback.nudge_id == Nudge.id)
            .where(Feedback.user_id == user.id)
            .order_by(Feedback.created_at.desc(), Feedback.id.desc())
            .limit(max(1, min(limit, 100)))
        )
    ).all()
    return [(row[0], row[1]) for row in rows]
