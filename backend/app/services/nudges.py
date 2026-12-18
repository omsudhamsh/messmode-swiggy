from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.errors import AppError
from app.core.time import monday_of, now_ist, today_ist, utcnow_naive
from app.db.base import new_id
from app.models.core import Hostel, User
from app.models.menu import Menu
from app.models.nudge import Nudge
from app.models.ops import Event, JobRun, PushSubscription
from app.schemas import NudgeJobOut
from app.services.events import record_event
from app.services.notify import nudge_email_html, push_configured, send_email, send_web_push
from app.services.tonight import dinner_nudge_at, evaluate_evening, nudge_copy

logger = logging.getLogger(__name__)

_JOB_LOCK = asyncio.Lock()
PAGE_SIZE = 500


async def _event_exists(db: AsyncSession, name: str, user_id: str, props: dict[str, Any]) -> bool:
    rows = (
        await db.execute(select(Event).where(Event.user_id == user_id, Event.name == name))
    ).scalars().all()
    for row in rows:
        existing = row.props or {}
        if all(existing.get(key) == value for key, value in props.items()):
            return True
    return False


async def run_nudge_job(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    *,
    service_date: date,
    meal_slot: str = "dinner",
    trigger: str = "manual",
) -> NudgeJobOut:
    """Run the dinner nudge pass for one date/slot. Idempotent per (user, date, slot)."""
    if meal_slot != "dinner":
        raise AppError("VALIDATION_ERROR", "Only dinner nudges are enabled in v1.", 422)

    if _JOB_LOCK.locked():
        raise AppError("JOB_IN_PROGRESS", "A nudge run is already in progress.", 409, retryable=True)

    async with _JOB_LOCK, session_factory() as db:
        db.info["session_factory"] = session_factory
        lock_key = f"nudge:{service_date.isoformat()}:{meal_slot}"
        is_postgres = db.bind is not None and db.bind.dialect.name == "postgresql"
        advisory_held = False
        if is_postgres:
            got = (
                await db.execute(text("SELECT pg_try_advisory_lock(hashtext(:k))"), {"k": lock_key})
            ).scalar()
            if not got:
                raise AppError("JOB_IN_PROGRESS", "A nudge run is already in progress.", 409, retryable=True)
            advisory_held = True
            await db.commit()

        job_run_id = new_id()
        job_name = f"nudge:{service_date.isoformat()}:{meal_slot}"
        db.add(
            JobRun(
                id=job_run_id,
                job=job_name,
                started_at=utcnow_naive(),
                status="running",
                stats={"trigger": trigger},
            )
        )
        await db.commit()

        stats: dict[str, Any] = {
            "eligible": 0,
            "matched": 0,
            "nudged": 0,
            "already_nudged": 0,
            "unmatched": 0,
            "insufficient_options": 0,
            "holdout": 0,
            "menus_missing": 0,
            "push_sent": 0,
            "email_sent": 0,
            "errors": 0,
        }
        status = "failed"
        try:
            job_now = now_ist()
            if service_date != today_ist():
                job_now = dinner_nudge_at(service_date, settings.dinner_service_time)
            await _run_batch(
                db,
                settings,
                stats,
                service_date=service_date,
                meal_slot=meal_slot,
                job_now=job_now,
            )
            status = "ok"
        except Exception:
            logger.exception("Nudge job aborted")
            await db.rollback()
            stats["errors"] += 1
            status = "failed"
        finally:
            try:
                refreshed = await db.get(JobRun, job_run_id)
                if refreshed is not None:
                    refreshed.status = status
                    refreshed.finished_at = utcnow_naive()
                    refreshed.stats = {
                        **stats,
                        "trigger": trigger,
                        "date": service_date.isoformat(),
                        "slot": meal_slot,
                    }
                    await db.commit()
            except Exception:
                logger.exception("Failed to finalize job run %s", job_run_id)
                await db.rollback()
            if advisory_held:
                try:
                    await db.execute(text("SELECT pg_advisory_unlock(hashtext(:k))"), {"k": lock_key})
                    await db.commit()
                except Exception:
                    logger.warning("Failed to release advisory lock %s", lock_key)

        return NudgeJobOut(
            job_run_id=job_run_id,
            job=job_name,
            status=status,
            date=service_date,
            slot=meal_slot,
            stats={**stats, "trigger": trigger},
        )


async def _run_batch(
    db: AsyncSession,
    settings: Settings,
    stats: dict[str, Any],
    *,
    service_date: date,
    meal_slot: str,
    job_now: datetime,
) -> None:
    # Plain snapshots (not ORM instances) so a per-user rollback can never expire them.
    hostel_rows = (await db.execute(select(Hostel.id, Hostel.mess_close_time))).all()
    hostels: dict[str, SimpleNamespace] = {
        str(hid): SimpleNamespace(id=str(hid), mess_close_time=str(close)) for hid, close in hostel_rows
    }
    menu_hostel_ids = set(
        (
            await db.execute(
                select(Menu.hostel_id).where(Menu.week_start == monday_of(service_date), Menu.status == "published")
            )
        )
        .scalars()
        .all()
    )

    offset = 0
    while True:
        user_ids = (
            await db.execute(
                select(User.id)
                .where(User.role == "student", User.onboarded_at.is_not(None), User.hostel_id.is_not(None))
                .order_by(User.id.asc())
                .limit(PAGE_SIZE)
                .offset(offset)
            )
        ).scalars().all()
        if not user_ids:
            break
        offset += PAGE_SIZE
        for user_id in user_ids:
            stats["eligible"] += 1
            try:
                user = await db.get(User, user_id)
                if user is None:
                    continue
                hostel = hostels.get(user.hostel_id or "")
                if hostel is None or hostel.id not in menu_hostel_ids:
                    stats["menus_missing"] += 1
                    continue

                existing = (
                    await db.execute(
                        select(Nudge).where(
                            Nudge.user_id == user.id,
                            Nudge.service_date == service_date,
                            Nudge.meal_slot == meal_slot,
                        )
                    )
                ).scalar_one_or_none()
                if existing is not None and existing.status == "sent":
                    stats["already_nudged"] += 1
                    continue

                if user.pilot_cohort == "holdout":
                    stats["holdout"] += 1
                    props = {"date": service_date.isoformat(), "slot": meal_slot}
                    if not await _event_exists(db, "nudge_holdout", user.id, props):
                        record_event(db, "nudge_holdout", user_id=user.id, props=props)
                    await db.commit()
                    continue

                evaluation = await evaluate_evening(
                    db, settings, user, hostel=hostel, service_date=service_date, meal_slot=meal_slot, now=job_now
                )
                if evaluation.match is None or evaluation.nudge is None:
                    stats["unmatched"] += 1
                    props = {"date": service_date.isoformat(), "slot": meal_slot}
                    if not await _event_exists(db, "nudge_skipped", user.id, props):
                        record_event(db, "nudge_skipped", user_id=user.id, props=props)
                    await db.commit()
                    continue
                if len(evaluation.recommendations) < 3:
                    stats["insufficient_options"] += 1
                    props = {
                        "date": service_date.isoformat(),
                        "slot": meal_slot,
                        "reason": "fewer_than_three_affordable_options",
                    }
                    if not await _event_exists(db, "nudge_skipped", user.id, props):
                        record_event(db, "nudge_skipped", user_id=user.id, props=props)
                    await db.commit()
                    continue

                stats["matched"] += 1
                nudge = evaluation.nudge
                title, body = nudge_copy(user.max_price, hostel.mess_close_time, len(evaluation.recommendations))
                nudge.title = title
                nudge.body = body

                channel = "inapp"
                subs = (
                    await db.execute(select(PushSubscription).where(PushSubscription.user_id == user.id))
                ).scalars().all()
                if user.notify_opt_in and subs and push_configured(settings):
                    payload = {
                        "title": title,
                        "body": body,
                        "url": f"/?nudge={nudge.id}",
                        "tag": f"nudge-{service_date.isoformat()}",
                        "nudge_id": nudge.id,
                    }
                    delivered = False
                    for sub in subs:
                        sent, stale = await send_web_push(settings, sub, payload)
                        if sent:
                            delivered = True
                        if stale:
                            await db.delete(sub)
                    if delivered:
                        channel = "push"
                        stats["push_sent"] += 1
                if channel == "inapp" and user.notify_opt_in and settings.resend_api_key:
                    url = f"{settings.web_base_url.rstrip('/')}/?nudge={nudge.id}"
                    sent = await send_email(settings, user.email, title, nudge_email_html(title, body, url))
                    if sent:
                        channel = "email"
                        stats["email_sent"] += 1

                nudge.status = "sent"
                nudge.channel = channel
                nudge.sent_at = utcnow_naive()
                record_event(
                    db,
                    "nudge_sent",
                    user_id=user.id,
                    props={"nudge_id": nudge.id, "channel": channel, "recs": len(evaluation.recommendations)},
                )
                await db.commit()
                stats["nudged"] += 1
            except Exception as exc:
                logger.exception("Nudge failed for user %s: %s", user_id, type(exc).__name__)
                await db.rollback()
                stats["errors"] += 1
                continue
