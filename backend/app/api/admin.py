from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_admin
from app.core.time import utcnow_naive
from app.models.core import User
from app.models.nudge import Nudge, Recommendation
from app.models.ops import JobRun, McpCall
from app.models.order import Feedback, Order, OrderIntent
from app.schemas import (
    FunnelOut,
    FunnelStage,
    JobRunOut,
    JobRunsOut,
    McpCallOut,
    McpCallsOut,
)
from app.services.events import record_event

router = APIRouter(prefix="/v1/admin", tags=["admin"])


def _pct(current: int, previous: int | None) -> float | None:
    if not previous:
        return None
    return round(current / previous * 100, 1)


@router.get("/funnel", response_model=FunnelOut)
async def funnel(
    days: int = Query(default=30, ge=1, le=365),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> FunnelOut:
    cutoff = utcnow_naive() - timedelta(days=days)

    nudges_sent = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Nudge)
                .where(Nudge.status == "sent", Nudge.sent_at.is_not(None), Nudge.sent_at >= cutoff)
            )
        ).scalar_one()
    )
    nudges_opened = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Nudge)
                .where(
                    Nudge.status == "sent",
                    Nudge.sent_at.is_not(None),
                    Nudge.sent_at >= cutoff,
                    Nudge.opened_at.is_not(None),
                )
            )
        ).scalar_one()
    )

    intent_scope = (
        select(func.count())
        .select_from(OrderIntent)
        .join(Recommendation, OrderIntent.recommendation_id == Recommendation.id)
        .join(Nudge, Recommendation.nudge_id == Nudge.id)
        .where(
            OrderIntent.created_at >= cutoff,
            Nudge.status == "sent",
            Nudge.sent_at.is_not(None),
            Nudge.sent_at >= cutoff,
        )
    )
    meals_viewed = int((await db.execute(intent_scope)).scalar_one())

    order_scope = (
        select(func.count(), func.coalesce(func.sum(Order.total), 0))
        .select_from(Order)
        .join(OrderIntent, Order.intent_id == OrderIntent.id)
        .join(Recommendation, OrderIntent.recommendation_id == Recommendation.id)
        .join(Nudge, Recommendation.nudge_id == Nudge.id)
        .where(
            Order.created_at >= cutoff,
            Nudge.status == "sent",
            Nudge.sent_at.is_not(None),
            Nudge.sent_at >= cutoff,
        )
    )
    orders_row = (await db.execute(order_scope)).one()
    orders_placed = int(orders_row[0] or 0)
    order_value = int(orders_row[1] or 0)

    feedback_count = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Feedback)
                .join(Nudge, Feedback.nudge_id == Nudge.id)
                .where(
                    Feedback.created_at >= cutoff,
                    Nudge.status == "sent",
                    Nudge.sent_at.is_not(None),
                    Nudge.sent_at >= cutoff,
                )
            )
        ).scalar_one()
    )

    stages = []
    previous: int | None = None
    for key, label, count in [
        ("nudges_sent", "Nudges sent", nudges_sent),
        ("nudges_opened", "Nudges opened", nudges_opened),
        ("meals_viewed", "Meals viewed", meals_viewed),
        ("orders_placed", "Orders placed", orders_placed),
        ("feedback", "Feedback", feedback_count),
    ]:
        stages.append(
            FunnelStage(
                key=key,
                label=label,
                count=count,
                conversion_from_previous=_pct(count, previous),
            )
        )
        previous = count

    students = int(
        (
            await db.execute(
                select(func.count())
                .select_from(User)
                .where(User.role == "student", User.onboarded_at.is_not(None))
            )
        ).scalar_one()
    )
    treated = int(
        (
            await db.execute(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "student",
                    User.onboarded_at.is_not(None),
                    User.pilot_cohort == "treated",
                )
            )
        ).scalar_one()
    )
    holdout = int(
        (
            await db.execute(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "student",
                    User.onboarded_at.is_not(None),
                    User.pilot_cohort == "holdout",
                )
            )
        ).scalar_one()
    )
    record_event(db, "admin_view", user_id=admin.id, props={"resource": "funnel", "days": days})
    await db.commit()
    return FunnelOut(
        days=days,
        stages=stages,
        totals={
            "students": students,
            "treated": treated,
            "holdout": holdout,
            "order_value_inr": order_value,
        },
    )


@router.get("/mcp-calls", response_model=McpCallsOut)
async def mcp_calls(
    limit: int = Query(default=50, ge=1, le=200),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpCallsOut:
    rows = (
        await db.execute(select(McpCall).order_by(McpCall.created_at.desc()).limit(limit))
    ).scalars().all()
    record_event(db, "admin_view", user_id=admin.id, props={"resource": "mcp_calls"})
    await db.commit()
    return McpCallsOut(items=[McpCallOut.model_validate(row) for row in rows])


@router.get("/job-runs", response_model=JobRunsOut)
async def job_runs(
    limit: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> JobRunsOut:
    rows = (
        await db.execute(select(JobRun).order_by(JobRun.created_at.desc()).limit(limit))
    ).scalars().all()
    record_event(db, "admin_view", user_id=admin.id, props={"resource": "job_runs"})
    await db.commit()
    return JobRunsOut(items=[JobRunOut.model_validate(row) for row in rows])
