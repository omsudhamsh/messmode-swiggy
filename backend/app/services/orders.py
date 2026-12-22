from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.time import now_ist, utcnow_naive
from app.models.core import User
from app.models.nudge import Nudge, Recommendation
from app.models.order import Order, OrderIntent
from app.providers.food.base import CART_CAP_RUPEES, Cart, MealCandidate
from app.providers.food.registry import build_provider
from app.schemas import CartItemOut, CartOut, OrderIntentOut, OrderOut
from app.services.events import record_event

logger = logging.getLogger(__name__)

INTENT_TTL_MINUTES = 15
AMBIGUOUS_CODES = {"MCP_TIMEOUT", "MCP_UPSTREAM"}


def order_to_out(order: Order, *, provider_status: dict | None = None) -> OrderOut:
    raw = order.raw or {}
    eta_text = None
    if provider_status and provider_status.get("eta_text"):
        eta_text = str(provider_status["eta_text"])
    elif raw.get("arrives_by"):
        eta_text = f"Arriving by {raw['arrives_by']}"
    status = order.status
    if provider_status and provider_status.get("status"):
        status = str(provider_status["status"])
    return OrderOut(
        id=order.id,
        status=status,
        provider=order.provider,
        provider_order_id=order.provider_order_id,
        total=order.total,
        payment_method=order.payment_method,
        placed_at=order.placed_at,
        restaurant_name=raw.get("restaurant_name"),
        item_name=raw.get("item_name"),
        eta_text=eta_text,
    )


def intent_to_out(intent: OrderIntent, cart: Cart) -> OrderIntentOut:
    data = cart.to_dict()
    cart_out = CartOut(
        provider=data["provider"],
        restaurant_id=data["restaurant_id"],
        restaurant_name=data["restaurant_name"],
        items=[CartItemOut(**item) for item in data["items"]],
        item_total=data["item_total"],
        delivery_fee=data["delivery_fee"],
        taxes=data["taxes"],
        to_pay=data["to_pay"],
        eta_min=data["eta_min"],
        address_label=data["address_label"],
        deep_link=data["deep_link"] if data["provider"] == "swiggy" else None,
    )
    return OrderIntentOut(intent_id=intent.id, cart=cart_out, expires_at=intent.expires_at)


def ensure_user_budget(user: User, cart: Cart) -> None:
    if cart.to_pay > user.max_price:
        raise AppError(
            "BUDGET_EXCEEDED",
            f"This cart totals ₹{cart.to_pay}, above your ₹{user.max_price} all-in budget.",
            409,
        )


async def prepare_order(
    db: AsyncSession, settings: Settings, user: User, recommendation_id: str
) -> OrderIntentOut:
    rec = await db.get(Recommendation, recommendation_id)
    if rec is None:
        raise AppError("NOT_FOUND", "That meal is no longer available. Refresh tonight's picks.", 404)
    nudge = await db.get(Nudge, rec.nudge_id)
    if nudge is None or nudge.user_id != user.id:
        raise AppError("NOT_FOUND", "That meal is no longer available. Refresh tonight's picks.", 404)
    if rec.expires_at is not None and rec.expires_at <= utcnow_naive():
        raise AppError("RECOMMENDATION_EXPIRED", "That price expired. Refresh tonight's picks.", 409, retryable=True)

    existing = (
        await db.execute(
            select(OrderIntent)
            .where(
                OrderIntent.user_id == user.id,
                OrderIntent.recommendation_id == rec.id,
                OrderIntent.status == "open",
                OrderIntent.expires_at > utcnow_naive(),
            )
            .order_by(OrderIntent.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing_cart = Cart.from_dict(existing.cart_snapshot)
        if existing_cart.to_pay > CART_CAP_RUPEES:
            raise AppError(
                "CART_CAP_EXCEEDED",
                f"Swiggy Builders Club orders are capped at ₹{CART_CAP_RUPEES}. This cart is ₹{existing_cart.to_pay}.",
                409,
            )
        ensure_user_budget(user, existing_cart)
        return intent_to_out(existing, existing_cart)

    payload = rec.payload or {}
    candidate = MealCandidate(
        provider=rec.provider,
        restaurant_id=rec.restaurant_id,
        restaurant_name=rec.restaurant_name,
        item_id=rec.item_id,
        item_name=rec.item_name,
        price=rec.price,
        eta_min=rec.eta_min,
        rating=rec.rating,
        estimated_to_pay=payload.get("estimated_total"),
        diet=str(payload.get("diet", "veg")),
        deep_link=rec.deep_link,
        raw=dict(payload.get("raw") or {}),
    )
    provider = build_provider(rec.provider, settings, db.info.get("session_factory"))
    cart = await provider.build_cart(user, candidate)
    if cart.to_pay > CART_CAP_RUPEES:
        raise AppError(
            "CART_CAP_EXCEEDED",
            f"Swiggy Builders Club orders are capped at ₹{CART_CAP_RUPEES}. This cart is ₹{cart.to_pay}.",
            409,
        )
    ensure_user_budget(user, cart)

    intent = OrderIntent(
        user_id=user.id,
        recommendation_id=rec.id,
        cart_snapshot=cart.to_dict(),
        status="open",
        provider=rec.provider,
        expires_at=utcnow_naive() + timedelta(minutes=INTENT_TTL_MINUTES),
    )
    db.add(intent)
    await db.flush()
    result = intent_to_out(intent, cart)
    record_event(
        db,
        "meal_viewed",
        user_id=user.id,
        props={"recommendation_id": rec.id, "nudge_id": nudge.id, "provider": rec.provider},
    )
    record_event(
        db,
        "order_prepared",
        user_id=user.id,
        props={"intent_id": intent.id, "recommendation_id": rec.id, "provider": rec.provider, "total": cart.to_pay},
    )
    await db.commit()
    return result


async def confirm_order(
    db: AsyncSession,
    settings: Settings,
    user: User,
    *,
    intent_id: str,
    payment_method: str = "cash",
) -> OrderOut:
    intent = await db.get(OrderIntent, intent_id)
    if intent is None or intent.user_id != user.id:
        raise AppError("NOT_FOUND", "That checkout no longer exists. Review the meal again.", 404)

    existing = (
        await db.execute(select(Order).where(Order.intent_id == intent.id))
    ).scalar_one_or_none()
    if existing is not None:
        return order_to_out(existing)

    if intent.status == "placing":
        raise AppError(
            "ORDER_IN_PROGRESS",
            "We're still confirming your order. Check Activity in a moment.",
            409,
            retryable=True,
        )
    if intent.status != "open" or intent.expires_at <= utcnow_naive():
        if intent.status == "open":
            intent.status = "expired"
            await db.commit()
        raise AppError("INTENT_EXPIRED", "This checkout expired. Review the meal and try again.", 409, retryable=True)

    cart = Cart.from_dict(intent.cart_snapshot)
    if cart.to_pay > CART_CAP_RUPEES:
        raise AppError("CART_CAP_EXCEEDED", f"Orders are capped at ₹{CART_CAP_RUPEES}.", 409)
    ensure_user_budget(user, cart)

    # Claim the intent before touching the provider. If the process dies mid-placement the
    # intent stays `placing` and a retry is blocked (never double-places), while Activity still
    # shows any recovered order.
    intent.status = "placing"
    await db.commit()

    provider = build_provider(intent.provider, settings, db.info.get("session_factory"))
    placed = None
    try:
        placed = await provider.place_order(user, cart, payment_method, reference=intent.id)
    except AppError as exc:
        if exc.code in AMBIGUOUS_CODES and hasattr(provider, "recover_order"):
            placed = await provider.recover_order(user, intent.id, cart)  # type: ignore[attr-defined]
        if placed is None:
            intent.status = "failed"
            await db.commit()
            raise

    arrives_by = (now_ist() + timedelta(minutes=cart.eta_min)).strftime("%H:%M")
    nudge_id = None
    rec = await db.get(Recommendation, intent.recommendation_id)
    if rec is not None:
        nudge = await db.get(Nudge, rec.nudge_id)
        if nudge is not None:
            nudge_id = nudge.id

    order = Order(
        user_id=user.id,
        intent_id=intent.id,
        provider=placed.provider,
        provider_order_id=placed.provider_order_id,
        status="placed",
        total=cart.to_pay,
        payment_method=payment_method,
        placed_at=utcnow_naive(),
        raw={
            "restaurant_id": cart.restaurant_id,
            "restaurant_name": cart.restaurant_name,
            "item_name": cart.items[0].name if cart.items else "",
            "items": [{"name": i.name, "qty": i.qty, "price": i.price} for i in cart.items],
            "eta_min": cart.eta_min,
            "arrives_by": arrives_by,
            "address_label": cart.address_label,
            "provider_status": placed.status,
            "provider_raw": placed.raw,
            "nudge_id": nudge_id,
        },
    )
    db.add(order)
    intent.status = "placed"
    try:
        await db.flush()
    except IntegrityError:
        # Concurrent confirm won the race: return that order instead of placing twice.
        await db.rollback()
        winner = (
            await db.execute(select(Order).where(Order.intent_id == intent_id))
        ).scalar_one_or_none()
        if winner is not None:
            return order_to_out(winner)
        raise
    record_event(
        db,
        "order_placed",
        user_id=user.id,
        props={
            "order_id": order.id,
            "intent_id": intent.id,
            "provider": order.provider,
            "total": order.total,
            "nudge_id": nudge_id,
        },
    )
    await db.commit()
    return order_to_out(order)


async def list_orders(db: AsyncSession, user: User, limit: int = 50) -> list[Order]:
    limit = max(1, min(limit, 100))
    return list(
        (
            await db.execute(
                select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )
