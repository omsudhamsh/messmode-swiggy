from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.core.errors import AppError
from app.models.core import User
from app.models.nudge import Nudge
from app.models.ops import Event
from app.models.order import Order, OrderIntent
from app.providers.food.base import PlacedOrder
from tests.conftest import auth_headers, get_tonight, run_db, thursday


def _prepare(client, headers: dict[str, str], *, rec_index: int = 0):
    night = get_tonight(client, headers)
    rec = night["recommendations"][rec_index]
    resp = client.post("/v1/orders/prepare", headers=headers, json={"recommendation_id": rec["id"]})
    assert resp.status_code == 200, resp.text
    return night, resp.json()


async def _event_count(db, name: str) -> int:
    return int((await db.execute(select(func.count()).select_from(Event).where(Event.name == name))).scalar_one())


def test_prepare_and_confirm_are_idempotent(client) -> None:
    headers = auth_headers(client)
    night, intent = _prepare(client, headers)
    assert night["verdict"] == "skip"
    intent_id = intent["intent_id"]
    cart = intent["cart"]
    assert cart["provider"] == "mock" and cart["restaurant_name"] == "Sri Sai Tiffins"
    assert cart["items"] == [{"name": "Fried Rice + Manchurian", "qty": 1, "price": 99}]
    assert cart["item_total"] == 99 and cart["delivery_fee"] == 5 and cart["taxes"] == 5
    assert cart["to_pay"] == 109 and cart["eta_min"] == 22
    assert "Block A" in cart["address_label"] and cart["deep_link"] is None
    assert intent["expires_at"]

    again = client.post(
        "/v1/orders/prepare", headers=headers, json={"recommendation_id": night["recommendations"][0]["id"]}
    )
    assert again.status_code == 200 and again.json()["intent_id"] == intent_id

    confirm = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": intent_id, "payment_method": "cash"})
    assert confirm.status_code == 200, confirm.text
    order = confirm.json()
    assert order["status"] == "placed" and order["provider"] == "mock"
    assert order["provider_order_id"] == f"MOCK-{intent_id[:8].upper()}"
    assert order["total"] == 109 and order["payment_method"] == "cash"
    assert order["restaurant_name"] == "Sri Sai Tiffins" and order["item_name"] == "Fried Rice + Manchurian"
    assert order["placed_at"] is not None
    assert re.fullmatch(r"Arriving by \d{2}:\d{2}", order["eta_text"])

    replay = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": intent_id})
    assert replay.status_code == 200 and replay.json()["id"] == order["id"]

    history = client.get("/v1/orders", headers=headers).json()["items"]
    assert [o["id"] for o in history] == [order["id"]]

    detail = client.get(f"/v1/orders/{order['id']}", headers=headers)
    assert detail.status_code == 200 and detail.json()["id"] == order["id"]

    missing = client.get("/v1/orders/order_missing", headers=headers)
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"

    other_headers = auth_headers(client, "student01@cmrcet.demo")
    foreign = client.get(f"/v1/orders/{order['id']}", headers=other_headers)
    assert foreign.status_code == 404
    assert client.get("/v1/orders", headers=other_headers).json()["items"] == []

    async def _state(db):
        intents = (await db.execute(select(OrderIntent))).scalars().all()
        orders = (await db.execute(select(Order))).scalars().all()
        nudge = (await db.execute(select(Nudge).where(Nudge.id == night["nudge_id"]))).scalar_one_or_none()
        events = {
            name: await _event_count(db, name)
            for name in ("meal_viewed", "order_prepared", "order_placed")
        }
        return intents, orders, nudge, events

    intents, orders, nudge, events = run_db(client, _state)
    assert len(intents) == 1 and intents[0].status == "placed"
    assert len(orders) == 1 and orders[0].status == "placed"
    assert orders[0].raw["item_name"] == "Fried Rice + Manchurian" and orders[0].raw["eta_min"] == 22
    assert nudge is None  # tonight created only a draft nudge; no nudge row is referenced
    assert events == {"meal_viewed": 1, "order_prepared": 1, "order_placed": 1}


def test_prepare_rejects_unknown_or_foreign_recommendations(client) -> None:
    demo = auth_headers(client)
    other = auth_headers(client, "student01@cmrcet.demo")
    night = get_tonight(client, demo)
    rec_id = night["recommendations"][0]["id"]

    unknown = client.post("/v1/orders/prepare", headers=demo, json={"recommendation_id": "rec_missing"})
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "NOT_FOUND"

    foreign = client.post("/v1/orders/prepare", headers=other, json={"recommendation_id": rec_id})
    assert foreign.status_code == 404 and foreign.json()["error"]["code"] == "NOT_FOUND"

    async def _count(db):
        return int((await db.execute(select(func.count()).select_from(OrderIntent))).scalar_one())

    assert run_db(client, _count) == 0


def test_confirm_guards_expired_inflight_and_cart_cap(client) -> None:
    headers = auth_headers(client)
    night, intent = _prepare(client, headers)
    intent_id = intent["intent_id"]
    rec_id = night["recommendations"][0]["id"]

    async def _set_status(db, target_id: str, status: str):
        row = await db.get(OrderIntent, target_id)
        row.status = status

    async def _expire(db, target_id: str):
        row = await db.get(OrderIntent, target_id)
        row.expires_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)

    async def _patch_snapshot(db, target_id: str, field: str, value: object):
        row = await db.get(OrderIntent, target_id)
        snapshot = dict(row.cart_snapshot or {})
        snapshot[field] = value
        row.cart_snapshot = snapshot

    async def _count(db):
        orders = int((await db.execute(select(func.count()).select_from(Order))).scalar_one())
        row = await db.get(OrderIntent, intent_id)
        return orders, row.status

    # 1. Expired intent -> INTENT_EXPIRED, status flips to expired, nothing placed.
    run_db(client, lambda db: _expire(db, intent_id))
    expired = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": intent_id})
    assert expired.status_code == 409
    assert expired.json()["error"] == {
        "code": "INTENT_EXPIRED",
        "message": "This checkout expired. Review the meal and try again.",
        "retryable": True,
    }
    assert run_db(client, _count) == (0, "expired")

    # 2. Fresh prepare creates a new intent (old expired one is not reused).
    fresh = client.post("/v1/orders/prepare", headers=headers, json={"recommendation_id": rec_id}).json()
    fresh_id = fresh["intent_id"]
    assert fresh_id != intent_id

    # 3. In-flight claim -> ORDER_IN_PROGRESS (never places twice).
    run_db(client, lambda db: _set_status(db, fresh_id, "placing"))
    inflight = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": fresh_id})
    assert inflight.status_code == 409
    assert inflight.json()["error"]["code"] == "ORDER_IN_PROGRESS"
    assert inflight.json()["error"]["retryable"] is True

    # 4. Cart over the ₹1000 Swiggy cap -> CART_CAP_EXCEEDED, intent stays unconsumed.
    run_db(client, lambda db: _set_status(db, fresh_id, "open"))
    run_db(client, lambda db: _patch_snapshot(db, fresh_id, "to_pay", 1500))
    capped = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": fresh_id})
    assert capped.status_code == 409 and capped.json()["error"]["code"] == "CART_CAP_EXCEEDED"

    # 5. A total above the user's cap is rejected even if the global cap allows it.
    run_db(client, lambda db: _patch_snapshot(db, fresh_id, "to_pay", 123))
    over_budget = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": fresh_id})
    assert over_budget.status_code == 409
    assert over_budget.json()["error"]["code"] == "BUDGET_EXCEEDED"

    # Restoring the snapshot lets the same intent complete once.
    run_db(client, lambda db: _patch_snapshot(db, fresh_id, "to_pay", 109))
    placed = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": fresh_id})
    assert placed.status_code == 200 and placed.json()["total"] == 109

    # 6. Unknown intent id.
    unknown = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": "intent_missing"})
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "NOT_FOUND"

    async def _final(db):
        rows = (await db.execute(select(OrderIntent))).scalars().all()
        return {
            "intents": len(rows),
            "statuses": sorted(r.status for r in rows),
            "orders": int((await db.execute(select(func.count()).select_from(Order))).scalar_one()),
        }

    assert run_db(client, _final) == {"intents": 2, "statuses": ["expired", "placed"], "orders": 1}


def test_prepare_rejects_cart_above_all_in_budget(client, monkeypatch) -> None:
    headers = auth_headers(client)
    night = get_tonight(client, headers)
    rec = night["recommendations"][0]
    monkeypatch.setattr("app.providers.food.mock.DELIVERY_FEE", 99)

    response = client.post(
        "/v1/orders/prepare", headers=headers, json={"recommendation_id": rec["id"]}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BUDGET_EXCEEDED"
    assert "above your ₹120 all-in budget" in response.json()["error"]["message"]


def test_nudge_is_not_sent_without_affordable_cart_options(client) -> None:
    headers = auth_headers(client)
    date = thursday()
    assert client.patch("/v1/me", headers=headers, json={"max_price": 50}).status_code == 200

    response = client.post(
        "/v1/dev/run-nudge", headers=headers, params={"date": date.isoformat()}
    )
    assert response.status_code == 200

    async def _nudge_state(db):
        user = (await db.execute(select(User).where(User.email == "aarav@cmrcet.demo"))).scalar_one()
        nudge = (
            await db.execute(select(Nudge).where(Nudge.user_id == user.id, Nudge.service_date == date))
        ).scalar_one_or_none()
        sent = (
            await db.execute(
                select(func.count()).select_from(Event).where(
                    Event.name == "nudge_sent", Event.user_id == user.id
                )
            )
        ).scalar_one()
        return nudge, sent

    nudge, sent = run_db(client, _nudge_state)
    assert nudge is not None and nudge.status == "draft"
    assert sent == 0


class _FlakySwiggy:
    def __init__(self, *, recover: bool):
        self.name = "swiggy"
        self.recover = recover
        self.place_calls = 0
        self.recover_calls = 0

    async def place_order(self, user, cart, payment_method, reference):
        self.place_calls += 1
        raise AppError("MCP_TIMEOUT", "Swiggy MCP timed out.", 504, retryable=True)

    async def build_cart(self, user, candidate):
        raise AssertionError("build_cart must not be called while confirm is in flight")

    async def recover_order(self, user, reference, cart=None):
        self.recover_calls += 1
        assert cart is not None
        if not self.recover:
            return None
        return PlacedOrder(
            provider="swiggy",
            provider_order_id="SW-ORD-777",
            status="placed",
            raw={"recovered": True, "reference": reference},
        )


def test_ambiguous_provider_failure_recovers_or_fails_without_double_place(client, monkeypatch) -> None:
    headers = auth_headers(client)
    night, intent = _prepare(client, headers)

    async def _mark_swiggy(db, target_id: str):
        row = await db.get(OrderIntent, target_id)
        row.provider = "swiggy"

    run_db(client, lambda db: _mark_swiggy(db, intent["intent_id"]))

    # Prepare the second intent while the real provider factory is still active.
    second = client.post(
        "/v1/orders/prepare", headers=headers, json={"recommendation_id": night["recommendations"][1]["id"]}
    ).json()
    second_id = second["intent_id"]
    run_db(client, lambda db: _mark_swiggy(db, second_id))

    # Case A: ambiguous timeout, but the order actually landed -> recover and record once.
    recovered_provider = _FlakySwiggy(recover=True)
    monkeypatch.setattr("app.services.orders.build_provider", lambda *args, **kwargs: recovered_provider)
    first = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": intent["intent_id"]})
    assert first.status_code == 200, first.text
    order = first.json()
    assert order["provider"] == "swiggy" and order["provider_order_id"] == "SW-ORD-777"
    assert order["status"] == "placed" and order["total"] == 109
    assert recovered_provider.place_calls == 1 and recovered_provider.recover_calls == 1

    replay = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": intent["intent_id"]})
    assert replay.status_code == 200 and replay.json()["id"] == order["id"]
    assert recovered_provider.place_calls == 1 and recovered_provider.recover_calls == 1

    # Case B: ambiguous timeout and nothing was placed -> failed, retry blocked, one place attempt only.
    failed_provider = _FlakySwiggy(recover=False)
    monkeypatch.setattr("app.services.orders.build_provider", lambda *args, **kwargs: failed_provider)

    failed = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": second_id})
    assert failed.status_code == 504
    assert failed.json()["error"]["code"] == "MCP_TIMEOUT" and failed.json()["error"]["retryable"] is True
    assert failed_provider.place_calls == 1 and failed_provider.recover_calls == 1

    retry = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": second_id})
    assert retry.status_code == 409 and retry.json()["error"]["code"] == "INTENT_EXPIRED"
    assert failed_provider.place_calls == 1

    async def _state(db):
        intents = {row.id: row.status for row in (await db.execute(select(OrderIntent))).scalars().all()}
        orders = int((await db.execute(select(func.count()).select_from(Order))).scalar_one())
        placed_events = await _event_count(db, "order_placed")
        return intents, orders, placed_events

    intents, orders, placed_events = run_db(client, _state)
    assert intents[intent["intent_id"]] == "placed" and intents[second_id] == "failed"
    assert orders == 1 and placed_events == 1


def test_order_detail_fetches_mock_eta_from_stored_arrival(client) -> None:
    headers = auth_headers(client)
    _, intent = _prepare(client, headers, rec_index=1)
    assert intent["cart"]["restaurant_name"] == "Annapurna Mini Meals" and intent["cart"]["to_pay"] == 119
    order = client.post("/v1/orders/confirm", headers=headers, json={"intent_id": intent["intent_id"]}).json()
    assert order["total"] == 119 and order["item_name"] == "Mini Thali + Curd Rice"
    detail = client.get(f"/v1/orders/{order['id']}", headers=headers).json()
    assert detail["eta_text"] == order["eta_text"]
    assert detail["restaurant_name"] == "Annapurna Mini Meals"
