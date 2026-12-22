from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.time import IST, close_datetime_ist, parse_demo_at, utcnow_naive
from app.models.core import Hostel, User
from app.models.menu import Menu
from app.models.nudge import Nudge, Recommendation
from app.models.order import Feedback
from app.providers.food.base import MealQuery
from app.providers.food.registry import build_provider, desired_provider_name
from app.schemas import RecommendationOut, TonightOut, TriggerDishOut, TriggerOut
from app.services.events import record_event
from app.services.matching import MatchResult, MenuDish, compute_match
from app.services.menus import (
    dinner_items_with_dishes,
    get_published_menu,
    user_dislike_weights,
    week_dinner_counts,
)
from app.services.ranking import MIN_WINDOW_MINUTES, RankedMeal, rank_meals

RECS_TTL_MINUTES = 150
EMPTY_RECS_TTL_MINUTES = 10
SWIGGY_COOLDOWN_SECONDS = 120
SWIGGY_RATE_LIMIT_COOLDOWN_SECONDS = 60
NUDGE_LEAD_MINUTES = 90
NUDGE_TITLE = "Tonight's mess has a dish you usually skip."
RANK_ORDER = {"cheapest": 0, "fastest": 1, "best_value": 2}

# If Swiggy MCP fails, don't hammer it on every Tonight refresh for the next two minutes.
_SWIGGY_COOLDOWN: dict[str, tuple[float, str]] = {}


def reset_swiggy_cooldown() -> None:
    _SWIGGY_COOLDOWN.clear()


def service_phase(now: datetime, close_dt: datetime) -> tuple[str, int]:
    """Return (upcoming|closing|closed, minutes_to_close)."""
    minutes = int((close_dt - now).total_seconds() // 60)
    if minutes <= 0:
        return "closed", 0
    if minutes <= 45:
        return "closing", minutes
    return "upcoming", minutes


def pretty_close(hhmm: str) -> str:
    try:
        hour, minute = (int(part) for part in hhmm.split(":")[:2])
    except (ValueError, AttributeError):
        return hhmm
    display_hour = hour % 12 or 12
    return f"{display_hour}:{minute:02d}"


def dinner_nudge_at(service_date: date, dinner_service_time: str) -> datetime:
    service_time = datetime.strptime(dinner_service_time, "%H:%M").time()
    return datetime.combine(service_date, service_time, tzinfo=IST) - timedelta(
        minutes=NUDGE_LEAD_MINUTES
    )


def nudge_copy(max_price: int, close_hhmm: str, rec_count: int) -> tuple[str, str]:
    close_label = pretty_close(close_hhmm)
    if rec_count >= 3:
        body = (
            f"3 meals for ₹{max_price} or less total can reach you before {close_label}. "
            "Review the cart before ordering."
        )
    elif rec_count > 0:
        plural = "meal" if rec_count == 1 else "meals"
        body = (
            f"{rec_count} {plural} for ₹{max_price} or less total can reach you before {close_label}. "
            "Review the cart before ordering."
        )
    else:
        body = f"Open Mess Mode to see your options before mess closes at {close_label}."
    return NUDGE_TITLE, body


@dataclass
class EveningEvaluation:
    service_date: date
    meal_slot: str
    now: datetime
    close_dt: datetime
    menu: Menu | None = None
    match: MatchResult | None = None
    nudge: Nudge | None = None
    recommendations: list[Recommendation] = field(default_factory=list)
    recs_note: str | None = None
    provider_used: str = "mock"


def recommendation_to_out(rec: Recommendation) -> RecommendationOut:
    payload = rec.payload or {}
    estimated_total = payload.get("estimated_total")
    rating = rec.rating if rec.rating > 0 else None
    return RecommendationOut(
        id=rec.id,
        rank=rec.rank_label,
        provider=rec.provider,
        restaurant_id=rec.restaurant_id,
        restaurant_name=rec.restaurant_name,
        item_id=rec.item_id,
        item=rec.item_name,
        price=rec.price,
        estimated_total=int(estimated_total) if estimated_total is not None else None,
        eta_min=rec.eta_min,
        rating=rating,
        arrives_by=rec.arrives_by,
        deep_link=rec.deep_link if rec.provider == "swiggy" else None,
    )


async def _batch_rows(db: AsyncSession, nudge_id: str, batch: str) -> list[Recommendation]:
    rows = (
        await db.execute(select(Recommendation).where(Recommendation.nudge_id == nudge_id))
    ).scalars().all()
    picked = [r for r in rows if (r.payload or {}).get("batch") == batch]
    picked.sort(key=lambda r: (RANK_ORDER.get(r.rank_label, 9), r.price, r.eta_min))
    return picked


async def ensure_recommendations(
    db: AsyncSession,
    settings: Settings,
    user: User,
    nudge: Nudge,
    *,
    anchor: datetime,
    window_minutes: int,
    cache_ttl_minutes: int = RECS_TTL_MINUTES,
    empty_cache_ttl_minutes: int = EMPTY_RECS_TTL_MINUTES,
) -> tuple[list[Recommendation], str | None, str]:
    """Return (recommendations, note, provider_used) for the nudge's current cached batch.

    Linked users never fall back to the demo catalogue: if live Swiggy cannot produce verified
    all-in totals, the response carries an honest empty state and the reason.
    """
    desired = await desired_provider_name(db, settings, user)
    now_utc = utcnow_naive()
    cooldown = _SWIGGY_COOLDOWN.get(user.id)
    cooling = bool(cooldown and cooldown[0] > time.monotonic())
    cache_fresh = bool(nudge.recs_batch and nudge.recs_expires_at and nudge.recs_expires_at > now_utc)

    if cache_fresh and nudge.recs_batch:
        stored = nudge.recs_provider or "mock"
        if stored == desired:
            rows = await _batch_rows(db, nudge.id, nudge.recs_batch)
            if not rows:
                return [], nudge.recs_note, stored
            if all(
                row.payload
                and row.payload.get("estimated_total") is not None
                and int(row.payload["estimated_total"]) <= user.max_price
                for row in rows
            ):
                return rows, nudge.recs_note, stored

    provider_used = desired
    note: str | None = None
    candidates: list[Any] = []

    async def _search(provider_name: str) -> list[Any]:
        provider = build_provider(provider_name, settings, db.info.get("session_factory"))
        query = MealQuery(
            service_date=nudge.service_date,
            meal_slot=nudge.meal_slot,
            max_price=user.max_price,
            diet=user.diet,
            window_minutes=window_minutes,
        )
        return await provider.search_meals(user, query)

    if provider_used == "swiggy" and window_minutes <= MIN_WINDOW_MINUTES:
        note = None  # rank_meals returns the "too late to order" note without a network call
    elif provider_used == "swiggy" and cooling and cooldown is not None:
        note = cooldown[1]
    else:
        try:
            candidates = await _search(provider_used)
        except AppError as exc:
            if provider_used == "mock":
                raise
            if exc.code in {"MCP_TIMEOUT", "MCP_UPSTREAM"}:
                _SWIGGY_COOLDOWN[user.id] = (
                    time.monotonic() + SWIGGY_COOLDOWN_SECONDS,
                    exc.message,
                )
            elif exc.code == "RATE_LIMITED":
                wait = (
                    exc.retry_after
                    if exc.retry_after and exc.retry_after > 0
                    else SWIGGY_RATE_LIMIT_COOLDOWN_SECONDS
                )
                _SWIGGY_COOLDOWN[user.id] = (time.monotonic() + wait, exc.message)
                empty_cache_ttl_minutes = min(empty_cache_ttl_minutes, 1)
            note = exc.message
            candidates = []

    rank = rank_meals(
        candidates,
        max_price=user.max_price,
        diet=user.diet,
        window_minutes=window_minutes,
        now=anchor,
    )
    if rank.note and (not note or rank.meals):
        note = rank.note if not note else f"{note} {rank.note}"

    batch = uuid.uuid4().hex
    ttl = cache_ttl_minutes if rank.meals else empty_cache_ttl_minutes
    expires = utcnow_naive() + timedelta(minutes=ttl)
    created: list[Recommendation] = []
    for ranked in rank.meals:
        rec = _rec_from_ranked(nudge.id, ranked, batch, expires)
        db.add(rec)
        created.append(rec)

    nudge.recs_batch = batch
    nudge.recs_provider = provider_used
    nudge.recs_expires_at = expires
    nudge.recs_note = note[:255] if note else None
    await db.flush()
    created.sort(key=lambda r: (RANK_ORDER.get(r.rank_label, 9), r.price, r.eta_min))
    return created, nudge.recs_note, provider_used


def _rec_from_ranked(nudge_id: str, ranked: RankedMeal, batch: str, expires: datetime) -> Recommendation:
    c = ranked.candidate
    return Recommendation(
        nudge_id=nudge_id,
        provider=c.provider,
        restaurant_id=c.restaurant_id,
        restaurant_name=c.restaurant_name,
        item_id=c.item_id,
        item_name=c.item_name,
        price=c.price,
        eta_min=c.eta_min,
        rating=c.rating or 0.0,
        rank_label=ranked.rank_label,
        arrives_by=ranked.arrives_by,
        deep_link=c.deep_link,
        payload={
            "batch": batch,
            "diet": c.diet,
            "estimated_total": c.estimated_to_pay,
            "raw": c.raw,
        },
        expires_at=expires,
    )


async def evaluate_evening(
    db: AsyncSession,
    settings: Settings,
    user: User,
    *,
    hostel: Hostel,
    service_date: date,
    meal_slot: str,
    now: datetime,
) -> EveningEvaluation:
    """Compute the verdict + recommendation batch for one student, persisting the draft nudge.

    Before the nudge, recommendations use the planned send time as their ETA anchor. After
    the nudge time, the current time drives the arrival window.
    """
    close_dt = close_datetime_ist(service_date, hostel.mess_close_time)
    anchor = max(now, dinner_nudge_at(service_date, settings.dinner_service_time))
    # TEMP(video): treat every dinner window as long enough to rank picks; revert on request.
    window_minutes = max(90, int((close_dt - anchor).total_seconds() // 60))
    desired = await desired_provider_name(db, settings, user)
    evaluation = EveningEvaluation(
        service_date=service_date,
        meal_slot=meal_slot,
        now=now,
        close_dt=close_dt,
        provider_used=desired,
    )

    menu = await get_published_menu(db, hostel.id, service_date)
    evaluation.menu = menu
    if meal_slot != "dinner":
        return evaluation
    if menu is None:
        if desired != "swiggy":
            evaluation.recs_note = (
                "No campus mess menu is published yet. Connect Swiggy to browse live options."
            )
            return evaluation

        nudge = (
            await db.execute(
                select(Nudge).where(
                    Nudge.user_id == user.id,
                    Nudge.service_date == service_date,
                    Nudge.meal_slot == meal_slot,
                )
            )
        ).scalar_one_or_none()
        if nudge is None:
            nudge = Nudge(
                user_id=user.id,
                menu_id=None,
                service_date=service_date,
                meal_slot=meal_slot,
                trigger_type="no_menu",
                trigger_dish_ids=[],
                status="draft",
                title="Campus menu unavailable",
                body="",
            )
            db.add(nudge)
            await db.flush()
        else:
            nudge.menu_id = None
            nudge.trigger_type = "no_menu"
            nudge.trigger_dish_ids = []
            nudge.status = "draft"

        live_window = max(0, int((close_dt - now).total_seconds() // 60))
        recs, note, provider_used = await ensure_recommendations(
            db,
            settings,
            user,
            nudge,
            anchor=now,
            window_minutes=live_window,
            cache_ttl_minutes=2,
            empty_cache_ttl_minutes=2,
        )
        evaluation.nudge = nudge
        evaluation.recommendations = recs
        evaluation.recs_note = (
            "No campus mess menu is published yet. "
            + (note or "Live Swiggy options are shown below and must arrive before this hostel closes.")
        )
        evaluation.provider_used = provider_used
        return evaluation

    items = await dinner_items_with_dishes(db, menu.id, service_date)
    dishes = [
        MenuDish(
            dish_id=item.dish_id,
            name=dish.canonical_name if dish is not None else item.raw_text,
            position=item.position,
            is_staple=bool(dish.is_staple) if dish is not None else False,
        )
        for item, dish in items
    ]
    weights = await user_dislike_weights(db, user.id)
    counts = await week_dinner_counts(db, menu.id)
    match = compute_match(
        dislike_weights=weights,
        dinner_dishes=dishes,
        week_counts=counts,
        avoid_repeats=user.avoid_repeats,
    )
    evaluation.match = match
    if match is None:
        return evaluation

    nudge = (
        await db.execute(
            select(Nudge).where(
                Nudge.user_id == user.id,
                Nudge.service_date == service_date,
                Nudge.meal_slot == meal_slot,
            )
        )
    ).scalar_one_or_none()
    if nudge is None:
        nudge = Nudge(
            user_id=user.id,
            menu_id=menu.id,
            service_date=service_date,
            meal_slot=meal_slot,
            trigger_type=match.trigger_type,
            trigger_dish_ids=match.dish_ids,
            status="draft",
            title=NUDGE_TITLE,
            body="",
        )
        db.add(nudge)
        await db.flush()
    else:
        nudge.menu_id = menu.id
        nudge.trigger_type = match.trigger_type
        nudge.trigger_dish_ids = match.dish_ids

    recs, note, provider_used = await ensure_recommendations(
        db, settings, user, nudge, anchor=anchor, window_minutes=window_minutes
    )
    title, body = nudge_copy(user.max_price, hostel.mess_close_time, len(recs))
    nudge.title = title
    nudge.body = body
    evaluation.nudge = nudge
    evaluation.recommendations = recs
    evaluation.recs_note = note
    evaluation.provider_used = provider_used
    return evaluation


async def load_tonight(
    db: AsyncSession, settings: Settings, user: User, *, at: str | None = None
) -> TonightOut:
    from app.core.time import now_ist

    now = now_ist()
    if at and settings.demo_mode and settings.is_dev_auth:
        try:
            parsed = parse_demo_at(at)
        except ValueError as exc:
            raise AppError("VALIDATION_ERROR", "Invalid `at` timestamp.", 422) from exc
        if parsed is not None:
            now = parsed
    service_date = now.date()
    desired = await desired_provider_name(db, settings, user)

    hostel = await db.get(Hostel, user.hostel_id) if user.hostel_id else None
    if hostel is None:
        record_event(
            db,
            "tonight_viewed",
            user_id=user.id,
            props={"verdict": "no_menu", "date": service_date.isoformat()},
        )
        await db.commit()
        return TonightOut(
            date=service_date,
            meal_slot="dinner",
            service_status="upcoming",
            mess_close_at="22:00",
            minutes_to_close=0,
            menu_published=False,
            verdict="no_menu",
            trigger=None,
            recommendations=[],
            recommendations_note="Pick your hostel to see tonight's menu.",
            feedback_prompt=False,
            nudge_id=None,
            provider_mode=desired,
            generated_at=now,
        )

    close_dt = close_datetime_ist(service_date, hostel.mess_close_time)
    service_status, minutes_to_close = service_phase(now, close_dt)
    evaluation = await evaluate_evening(
        db, settings, user, hostel=hostel, service_date=service_date, meal_slot="dinner", now=now
    )

    trigger: TriggerOut | None = None
    if evaluation.match is not None:
        trigger = TriggerOut(
            type=evaluation.match.trigger_type,
            dishes=[TriggerDishOut(id=t.dish_id, name=t.name) for t in evaluation.match.triggers],
            reason=evaluation.match.reason,
        )

    feedback_prompt = False
    nudge_id: str | None = None
    nudge = evaluation.nudge
    if nudge is not None and nudge.status == "sent":
        nudge_id = nudge.id
        if nudge.opened_at is None:
            nudge.opened_at = utcnow_naive()
            record_event(db, "nudge_opened", user_id=user.id, props={"nudge_id": nudge.id})
        existing_feedback = (
            await db.execute(select(Feedback.id).where(Feedback.user_id == user.id, Feedback.nudge_id == nudge.id))
        ).first()
        feedback_prompt = (now.hour, now.minute) >= (19, 45) and existing_feedback is None

    if evaluation.menu is None:
        verdict = "no_menu"
    elif evaluation.match is not None:
        verdict = "skip"
    else:
        verdict = "safe"

    record_event(
        db,
        "tonight_viewed",
        user_id=user.id,
        props={"verdict": verdict, "date": service_date.isoformat(), "nudge_id": nudge_id},
    )
    await db.commit()

    return TonightOut(
        date=service_date,
        meal_slot="dinner",
        service_status=service_status,
        mess_close_at=hostel.mess_close_time,
        minutes_to_close=minutes_to_close,
        menu_published=evaluation.menu is not None,
        verdict=verdict,
        trigger=trigger,
        recommendations=[recommendation_to_out(r) for r in evaluation.recommendations],
        recommendations_note=evaluation.recs_note,
        feedback_prompt=feedback_prompt,
        nudge_id=nudge_id,
        provider_mode=evaluation.provider_used,
        generated_at=now,
    )
