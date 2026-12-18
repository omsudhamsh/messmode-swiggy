from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db, rate_limit
from app.core.errors import AppError
from app.models.core import User
from app.models.order import Order
from app.providers.food.registry import build_provider, has_active_swiggy_link
from app.schemas import (
    ConfirmOrderRequest,
    OrderIntentOut,
    OrderOut,
    OrdersOut,
    PrepareOrderRequest,
)
from app.services.orders import confirm_order, list_orders, order_to_out, prepare_order

router = APIRouter(prefix="/v1/orders", tags=["orders"])


@router.post("/prepare", response_model=OrderIntentOut)
async def prepare(
    payload: PrepareOrderRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: None = Depends(rate_limit("orders_prepare", 20, 60)),
) -> OrderIntentOut:
    return await prepare_order(db, settings, user, payload.recommendation_id)


@router.post("/confirm", response_model=OrderOut)
async def confirm(
    payload: ConfirmOrderRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: None = Depends(rate_limit("orders_confirm", 3, 60)),
) -> OrderOut:
    return await confirm_order(
        db,
        settings,
        user,
        intent_id=payload.intent_id,
        payment_method=payload.payment_method,
    )


@router.get("", response_model=OrdersOut)
async def orders_list(
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrdersOut:
    orders = await list_orders(db, user, limit=limit)
    return OrdersOut(items=[order_to_out(o) for o in orders])


@router.get("/{order_id}", response_model=OrderOut)
async def order_detail(
    order_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OrderOut:
    order = await db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise AppError("NOT_FOUND", "We couldn't find that order.", 404)
    provider_status = None
    if (
        order.provider == "swiggy"
        and order.provider_order_id
        and await has_active_swiggy_link(db, user.id)
    ):
        try:
            provider = build_provider("swiggy", settings, db.info.get("session_factory"))
            provider_status = await provider.order_status(user, order.provider_order_id)
        except AppError:
            provider_status = None
    return order_to_out(order, provider_status=provider_status)
