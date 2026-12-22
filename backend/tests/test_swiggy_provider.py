from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.errors import AppError
from app.providers.food.base import Cart, CartLine, MealCandidate, MealQuery
from app.providers.food.swiggy import SwiggyFoodProvider, ToolOutput
from tests.conftest import make_settings

USER = SimpleNamespace(id="u_live")


class FakeSwiggy(SwiggyFoodProvider):
    """Replaces the MCP transport with canned documented payloads."""

    def __init__(self, settings: Any, responses: dict[str, Any]):
        super().__init__(settings, session_factory=None)
        self.responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def _call_tools(self, user_id: str, calls: list[tuple[str, dict[str, Any]]], *, tolerant: bool = False):
        outputs: list[ToolOutput] = []
        for name, args in calls:
            self.calls.append((name, args))
            handler = self.responses[name]
            result = handler(args) if callable(handler) else handler
            if isinstance(result, Exception):
                outputs.append(ToolOutput(name, error=str(result)))
            elif isinstance(result, ToolOutput):
                outputs.append(result)
            else:
                outputs.append(ToolOutput(name, data=result))
        return outputs


def _address_payload() -> dict[str, Any]:
    return {
        "addresses": [{"id": "a1", "addressLine": "Hostel Block A, CMRCET"}],
        "pagination": {"page": 1, "pageSize": 10, "total": 1, "totalPages": 1, "hasMore": False},
        "resolution": {"defaultAddressId": "a1", "resolutionSource": "ranked_saved_address"},
    }


def _restaurant_payload() -> dict[str, Any]:
    return {
        "restaurants": [
            {
                "id": "r1",
                "name": "Live Kitchen",
                "avgRating": 4.3,
                "deliveryTimeMinutes": 25,
                "availabilityStatus": "OPEN",
            },
            {
                "id": "r2",
                "name": "Closed Kitchen",
                "avgRating": 4.0,
                "deliveryTimeMinutes": 20,
                "availabilityStatus": "CLOSED",
            },
        ]
    }


def _menu_payload() -> dict[str, Any]:
    return {
        "items": [
            {
                "menu_item_id": "m1",
                "name": "Veg Thali",
                "price": 90,
                "isVeg": True,
                "inStock": 1,
                "restaurant_id": "r1",
                "restaurant_name": "Live Kitchen",
                "rating": "4.1",
                "hasVariants": False,
            },
            {
                "menu_item_id": "m2",
                "name": "Closed Dish",
                "price": 50,
                "isVeg": True,
                "inStock": 1,
                "restaurant_id": "r2",
                "restaurant_name": "Closed Kitchen",
                "hasVariants": False,
            },
            {
                "menu_item_id": "m3",
                "name": "Over Budget",
                "price": 200,
                "isVeg": True,
                "inStock": 1,
                "restaurant_id": "r1",
                "restaurant_name": "Live Kitchen",
                "hasVariants": False,
            },
        ]
    }


def _query(**overrides: Any) -> MealQuery:
    values: dict[str, Any] = {
        "service_date": date(2026, 12, 17),
        "max_price": 120,
        "diet": "veg",
        "window_minutes": 120,
    }
    values.update(overrides)
    return MealQuery(**values)


def _search_provider(tmp_path, *, to_pay: int = 107, cart_items: list[dict[str, Any]] | None = None) -> FakeSwiggy:
    settings = make_settings(tmp_path)

    def update(args: dict[str, Any]) -> dict[str, Any]:
        return {
            "data": {
                "cart_id": "c1",
                "items": [
                    {
                        "menu_item_id": args["cartItems"][0]["menu_item_id"],
                        "name": "Veg Thali",
                        "quantity": 1,
                        "final_price": 90,
                    }
                ],
                "pricing": {
                    "item_total": 90,
                    "delivery_charge": 12,
                    "taxes_and_charges": 5,
                    "to_pay": to_pay,
                },
            }
        }

    return FakeSwiggy(
        settings,
        {
            "get_addresses": _address_payload(),
            "search_restaurants": _restaurant_payload(),
            "search_menu": _menu_payload(),
            "get_food_cart": {"data": {"items": cart_items or []}},
            "update_food_cart": update,
            "flush_food_cart": {"statusCode": 200, "success": True},
        },
    )


def test_search_meals_quotes_real_cart_totals_and_skips_closed_restaurants(tmp_path) -> None:
    provider = _search_provider(tmp_path)
    results = asyncio.run(provider.search_meals(USER, _query()))

    assert len(results) == 1
    candidate = results[0]
    assert candidate.item_id == "m1"
    assert candidate.restaurant_id == "r1"
    assert candidate.restaurant_name == "Live Kitchen"
    assert candidate.estimated_to_pay == 107
    assert candidate.price == 90
    assert candidate.eta_min == 25
    assert candidate.rating == 4.1

    update_calls = [args for name, args in provider.calls if name == "update_food_cart"]
    assert update_calls[0]["cartItems"] == [{"menu_item_id": "m1", "quantity": 1}]
    assert update_calls[0]["addressId"] == "a1"
    assert update_calls[0]["restaurantName"] == "Live Kitchen"
    assert ("flush_food_cart", {}) in provider.calls  # quote leaves the account cart empty
    menu_calls = [args for name, args in provider.calls if name == "search_menu"]
    assert all(args["vegFilter"] == 1 for args in menu_calls)


def test_search_meals_accepts_live_empty_cart_envelope(tmp_path) -> None:
    provider = _search_provider(tmp_path)
    provider.responses["get_food_cart"] = {
        "statusCode": 0,
        "statusMessage": "Success",
        "successful": True,
        "data": None,
        "addressId": "a1",
    }

    results = asyncio.run(provider.search_meals(USER, _query()))

    assert len(results) == 1
    assert results[0].estimated_to_pay == 107
    assert ("flush_food_cart", {}) in provider.calls


def test_unwrap_rejects_live_unsuccessful_envelope() -> None:
    with pytest.raises(RuntimeError, match="Cart unavailable"):
        SwiggyFoodProvider._unwrap(
            {"statusCode": 400, "statusMessage": "Cart unavailable", "successful": False, "data": None}
        )
    assert SwiggyFoodProvider._cart_payload({"data": None}) == {}
    assert SwiggyFoodProvider._cart_payload(
        {"statusCode": 0, "successful": True, "data": None}
    ) == {"items": []}


def test_search_meals_enforces_all_in_budget(tmp_path) -> None:
    provider = _search_provider(tmp_path, to_pay=150)
    with pytest.raises(AppError) as exc:
        asyncio.run(provider.search_meals(USER, _query(max_price=120)))
    assert exc.value.code == "NO_MEALS_IN_BUDGET"
    assert "₹120" in exc.value.message


def test_search_meals_never_clobbers_an_existing_swiggy_cart(tmp_path) -> None:
    provider = _search_provider(tmp_path, cart_items=[{"menu_item_id": "personal", "name": "Personal", "quantity": 1}])
    with pytest.raises(AppError) as exc:
        asyncio.run(provider.search_meals(USER, _query()))
    assert exc.value.code == "SWIGGY_CART_BUSY"
    assert not [name for name, _ in provider.calls if name == "update_food_cart"]
    assert not [name for name, _ in provider.calls if name == "flush_food_cart"]


def test_search_meals_surfaces_quote_cart_cleanup_failure(tmp_path) -> None:
    provider = _search_provider(tmp_path)
    provider.responses["flush_food_cart"] = RuntimeError("cart flush failed")

    with pytest.raises(AppError) as exc:
        asyncio.run(provider.search_meals(USER, _query()))

    assert exc.value.code == "MCP_UPSTREAM"


@pytest.mark.parametrize(
    "update_response",
    [
        RuntimeError("update failed"),
        {"data": {"cart_id": "c1", "items": []}},
    ],
    ids=["all-updates-failed", "missing-pricing"],
)
def test_search_meals_cleans_up_quote_cart_when_updates_or_pricing_fail(
    tmp_path, update_response
) -> None:
    provider = _search_provider(tmp_path)
    provider.responses["update_food_cart"] = update_response

    with pytest.raises(AppError) as exc:
        asyncio.run(provider.search_meals(USER, _query()))

    assert exc.value.code == "MCP_UPSTREAM"
    assert [name for name, _ in provider.calls].count("flush_food_cart") == 1


def test_build_cart_uses_documented_cart_shape_and_reads_pricing(tmp_path) -> None:
    settings = make_settings(tmp_path)
    cart_payload = {
        "data": {
            "cart_id": "cart_9",
            "restaurant": {"id": "r1", "name": "Live Kitchen"},
            "items": [
                {
                    "menu_item_id": "m1",
                    "name": "Veg Thali",
                    "quantity": 1,
                    "final_price": 90,
                    "total": 90,
                    "subtotal": 90,
                }
            ],
            "pricing": {"item_total": 90, "delivery_charge": 12, "taxes_and_charges": 5, "to_pay": 107},
        },
        "addressId": "a1",
        "availablePaymentMethods": ["Cash"],
    }
    cart_reads = 0

    def get_cart(_args: dict[str, Any]) -> dict[str, Any]:
        nonlocal cart_reads
        cart_reads += 1
        if cart_reads == 1:
            return {"data": {"items": []}}
        return cart_payload

    provider = FakeSwiggy(
        settings,
        {"update_food_cart": cart_payload, "get_food_cart": get_cart},
    )
    candidate = MealCandidate(
        provider="swiggy",
        restaurant_id="r1",
        restaurant_name="Live Kitchen",
        item_id="m1",
        item_name="Veg Thali",
        price=90,
        eta_min=25,
        rating=4.3,
        estimated_to_pay=107,
        diet="veg",
        raw={"address_id": "a1", "address_label": "Hostel Block A", "cart_variants": {}},
    )
    cart = asyncio.run(provider.build_cart(USER, candidate))

    assert cart.to_pay == 107
    assert cart.item_total == 90
    assert cart.delivery_fee == 12
    assert cart.taxes == 5
    assert cart.restaurant_name == "Live Kitchen"
    assert cart.items[0].name == "Veg Thali" and cart.items[0].price == 90
    assert cart.raw["cart_id"] == "cart_9"
    assert cart.raw["available_payment_methods"] == ["Cash"]

    update_call = next(args for name, args in provider.calls if name == "update_food_cart")
    assert update_call["restaurantId"] == "r1"
    assert update_call["cartItems"] == [{"menu_item_id": "m1", "quantity": 1}]
    assert update_call["addressId"] == "a1"
    assert "items" not in update_call
    get_calls = [args for name, args in provider.calls if name == "get_food_cart"]
    assert get_calls == [{"addressId": "a1"}]


def test_build_cart_accepts_live_empty_cart_envelope(tmp_path) -> None:
    cart_payload = {
        "data": {
            "cart_id": "cart_live",
            "restaurant": {"id": "r1", "name": "Live Kitchen"},
            "items": [
                {"menu_item_id": "m1", "name": "Veg Thali", "quantity": 1, "final_price": 90}
            ],
            "pricing": {"item_total": 90, "delivery_charge": 12, "taxes_and_charges": 5, "to_pay": 107},
        }
    }
    reads = 0

    def get_cart(_args: dict[str, Any]) -> dict[str, Any]:
        nonlocal reads
        reads += 1
        if reads == 1:
            return {
                "statusCode": 0,
                "statusMessage": "Success",
                "successful": True,
                "data": None,
                "addressId": "a1",
            }
        return cart_payload

    provider = FakeSwiggy(
        make_settings(tmp_path),
        {"update_food_cart": cart_payload, "get_food_cart": get_cart},
    )
    candidate = MealCandidate(
        provider="swiggy",
        restaurant_id="r1",
        restaurant_name="Live Kitchen",
        item_id="m1",
        item_name="Veg Thali",
        price=90,
        eta_min=25,
        rating=4.3,
        estimated_to_pay=107,
        diet="veg",
        raw={"address_id": "a1", "address_label": "Hostel Block A", "cart_variants": {}},
    )

    cart = asyncio.run(provider.build_cart(USER, candidate))
    assert cart.to_pay == 107


def test_build_cart_falls_back_to_cart_read_when_update_lacks_quote(tmp_path) -> None:
    cart_payload = {
        "data": {
            "cart_id": "cart_fallback",
            "restaurant": {"id": "r1", "name": "Live Kitchen"},
            "items": [
                {"menu_item_id": "m1", "name": "Veg Thali", "quantity": 1, "final_price": 90}
            ],
            "pricing": {"item_total": 90, "delivery_charge": 12, "taxes_and_charges": 5, "to_pay": 107},
        }
    }
    reads = 0

    def get_cart(_args: dict[str, Any]) -> dict[str, Any]:
        nonlocal reads
        reads += 1
        if reads == 1:
            return {"statusCode": 0, "successful": True, "data": None}
        return cart_payload

    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "update_food_cart": {"statusCode": 0, "successful": True, "data": None},
            "get_food_cart": get_cart,
        },
    )
    candidate = MealCandidate(
        provider="swiggy",
        restaurant_id="r1",
        restaurant_name="Live Kitchen",
        item_id="m1",
        item_name="Veg Thali",
        price=90,
        eta_min=25,
        rating=4.3,
        estimated_to_pay=107,
        diet="veg",
        raw={"address_id": "a1", "address_label": "Hostel Block A", "cart_variants": {}},
    )

    cart = asyncio.run(provider.build_cart(USER, candidate))

    assert cart.to_pay == 107 and cart.items[0].name == "Veg Thali"
    get_calls = [args for name, args in provider.calls if name == "get_food_cart"]
    assert get_calls == [
        {"addressId": "a1"},
        {"addressId": "a1", "restaurantName": "Live Kitchen"},
    ]


def test_build_cart_does_not_invent_fee_breakdown_or_item_price(tmp_path) -> None:
    payload = {
        "data": {
            "cart_id": "cart_10",
            "restaurant": {"id": "r1", "name": "Live Kitchen"},
            "items": [
                {"menu_item_id": "m1", "name": "Veg Thali", "quantity": 1, "final_price": 91}
            ],
            "pricing": {"item_total": 91, "to_pay": 108},
        }
    }
    reads = 0

    def get_cart(_args: dict[str, Any]) -> dict[str, Any]:
        nonlocal reads
        reads += 1
        return {"data": {"items": []}} if reads == 1 else payload

    provider = FakeSwiggy(
        make_settings(tmp_path),
        {"get_food_cart": get_cart, "update_food_cart": payload},
    )
    candidate = MealCandidate(
        provider="swiggy",
        restaurant_id="r1",
        restaurant_name="Live Kitchen",
        item_id="m1",
        item_name="Veg Thali",
        price=90,
        eta_min=25,
        rating=None,
        estimated_to_pay=107,
        raw={"address_id": "a1", "address_label": "Hostel Block A"},
    )

    cart = asyncio.run(provider.build_cart(USER, candidate))

    assert cart.items[0].price == 91
    assert cart.delivery_fee is None
    assert cart.taxes is None
    assert cart.to_pay == 108


def _cart() -> Cart:
    return Cart(
        provider="swiggy",
        restaurant_id="r1",
        restaurant_name="Live Kitchen",
        items=[CartLine(name="Veg Thali", qty=1, price=90)],
        item_total=90,
        delivery_fee=12,
        taxes=5,
        to_pay=107,
        eta_min=25,
        address_label="Hostel Block A",
        raw={
            "address_id": "a1",
            "item_id": "m1",
            "cart_items": [{"menu_item_id": "m1", "quantity": 1}],
        },
    )


def _current_cart_payload(*, total: int = 107, item_id: str = "m1") -> dict[str, Any]:
    return {
        "data": {
            "restaurant": {"id": "r1", "name": "Live Kitchen"},
            "items": [{"menu_item_id": item_id, "name": "Veg Thali", "quantity": 1, "final_price": 90}],
            "pricing": {
                "item_total": 90,
                "delivery_charge": 12,
                "taxes_and_charges": 5,
                "to_pay": total,
            },
        }
    }


def test_place_order_uses_payment_options_and_documented_arguments(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "get_food_cart": _current_cart_payload(),
            "get_payment_options": {
                "cod": {"available": True, "id": "Cash", "displayName": "Cash"},
                "allMethods": [{"id": "Cash", "displayName": "Cash"}],
            },
            "place_food_order": {
                "orderId": "ord_1",
                "status": "CONFIRMED",
                "normalizedStatus": "success",
                "totalAmount": 107,
            },
        },
    )
    placed = asyncio.run(provider.place_order(USER, _cart(), "cash", "intent_1"))
    assert placed.provider_order_id == "ord_1"
    assert placed.status == "success"
    assert placed.raw["total_amount"] == 107
    place_call = next(args for name, args in provider.calls if name == "place_food_order")
    assert place_call == {"addressId": "a1", "paymentMethod": "Cash"}


def test_place_order_does_not_claim_success_for_pending_upi(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "get_food_cart": _current_cart_payload(),
            "get_payment_options": {"cod": {"available": True, "id": "Cash", "displayName": "Cash"}},
            "place_food_order": {
                "orderId": "ord_pending",
                "status": "PENDING_PAYMENT",
                "normalizedStatus": "pending",
            },
        },
    )
    with pytest.raises(AppError) as exc:
        asyncio.run(provider.place_order(USER, _cart(), "cash", "intent_1"))
    assert exc.value.code == "PAYMENT_PENDING"


def test_place_order_rejects_unconfirmed_provider_status(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "get_food_cart": _current_cart_payload(),
            "get_payment_options": {"cod": {"available": True, "id": "Cash"}},
            "place_food_order": {"orderId": "ord_failed", "status": "FAILED"},
        },
    )

    with pytest.raises(AppError) as exc:
        asyncio.run(provider.place_order(USER, _cart(), "cash", "intent_1"))

    assert exc.value.code == "ORDER_NOT_CONFIRMED"


def test_place_order_refuses_unavailable_cod(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "get_food_cart": _current_cart_payload(),
            "get_payment_options": {
                "cod": {"available": False, "id": "Cash", "displayName": "Cash"},
                "allMethods": [{"id": "UPI", "displayName": "UPI"}],
            }
        },
    )
    with pytest.raises(AppError) as exc:
        asyncio.run(provider.place_order(USER, _cart(), "cash", "intent_1"))
    assert exc.value.code == "PAYMENT_UNAVAILABLE"
    assert not [name for name, _ in provider.calls if name == "place_food_order"]


def test_place_order_refuses_cart_changed_since_confirmation(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "get_food_cart": _current_cart_payload(total=150),
            "get_payment_options": {"cod": {"available": True, "id": "Cash"}},
        },
    )
    with pytest.raises(AppError) as exc:
        asyncio.run(provider.place_order(USER, _cart(), "cash", "intent_1"))
    assert exc.value.code == "SWIGGY_CART_CHANGED"
    assert not [name for name, _ in provider.calls if name == "place_food_order"]


def test_recover_order_matches_restaurant_and_total(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "get_addresses": _address_payload(),
            "get_food_orders": {
                "orders": [
                    {
                        "orderId": "ord_1",
                        "restaurantId": "r1",
                        "restaurantName": "Live Kitchen",
                        "orderTotal": "107",
                        "orderStatus": "CONFIRMED",
                        "isActiveOrder": True,
                    }
                ]
            },
        },
    )
    placed = asyncio.run(provider.recover_order(USER, "intent_1", _cart()))
    assert placed is not None
    assert placed.provider_order_id == "ord_1"
    assert placed.raw["recovered"] is True
    orders_call = next(args for name, args in provider.calls if name == "get_food_orders")
    assert orders_call == {"addressId": "a1", "activeOnly": True, "orderCount": 15}


def test_recover_order_ignores_orders_with_a_different_total(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
            "get_addresses": _address_payload(),
            "get_food_orders": {
                "orders": [
                    {
                        "orderId": "ord_other",
                        "restaurantId": "r1",
                        "orderTotal": "250",
                        "orderStatus": "CONFIRMED",
                    }
                ]
            },
        },
    )
    assert asyncio.run(provider.recover_order(USER, "intent_1", _cart())) is None


def test_envelope_unwrapping_and_error_detection() -> None:
    fake_result = SimpleNamespace(
        structured_content={"success": True, "data": {"restaurants": [{"id": "r1"}]}},
        content=[],
    )

    parsed = SwiggyFoodProvider._parse_result(fake_result)
    assert SwiggyFoodProvider._unwrap(parsed) == {"restaurants": [{"id": "r1"}]}
    with pytest.raises(RuntimeError, match="boom"):
        SwiggyFoodProvider._unwrap({"success": False, "error": {"message": "boom"}})


def test_mcp_batch_uses_oauth_bearer_and_checks_server_tool_list(tmp_path, monkeypatch) -> None:
    provider = SwiggyFoodProvider(make_settings(tmp_path), session_factory=None)
    observed: dict[str, Any] = {}

    class AsyncContext:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    class FakeSession(AsyncContext):
        def __init__(self, *_args):
            pass

        async def initialize(self):
            return None

        async def list_tools(self, *, params=None):
            cursor = params.cursor if params else None
            observed.setdefault("listed_cursors", []).append(cursor)
            return SimpleNamespace(
                tools=[SimpleNamespace(name="get_addresses")] if cursor else [],
                next_cursor=None if cursor else "next-page",
            )

        async def call_tool(self, name, args):
            observed["called"] = (name, args)
            return SimpleNamespace(
                is_error=False,
                structured_content={"success": True, "data": {"addresses": []}},
                content=[],
            )

    def create_http(*, headers, timeout):
        observed["headers"] = headers
        observed["timeout"] = timeout
        return AsyncContext()

    @asynccontextmanager
    async def streamable(_url, *, http_client):
        yield "read", "write"

    monkeypatch.setattr(provider, "_sdk", lambda: (FakeSession, create_http, streamable))

    outputs = asyncio.run(
        provider._run_batch("oauth-access-token", [("get_addresses", {"page": 1})], tolerant=False)
    )

    assert observed["headers"]["Authorization"] == "Bearer oauth-access-token"
    assert observed["called"] == ("get_addresses", {"page": 1})
    assert observed["listed_cursors"] == [None, "next-page"]
    assert outputs[0].data == {"addresses": []}


def test_call_tools_gets_linked_users_oauth_token(tmp_path, monkeypatch) -> None:
    provider = SwiggyFoodProvider(make_settings(tmp_path), session_factory=object())
    observed: dict[str, Any] = {"token_calls": [], "open_calls": [], "run_calls": []}

    class DummyStack:
        async def aclose(self):
            return None

    async def get_token(_session_factory, _settings, user_id, *, force_refresh=False):
        observed["token_calls"].append((user_id, force_refresh))
        return "decrypted-linked-token"

    async def open_session(user_id, token):
        observed["open_calls"].append((user_id, token))
        return SimpleNamespace(
            user_id=user_id,
            token=token,
            session=None,
            available={"get_addresses"},
            responses=[],
            stack=DummyStack(),
        )

    async def run_tools(state, calls, *, tolerant):
        observed["run_calls"].append((state.token, calls))
        return [ToolOutput(name=name, data={"addresses": []}) for name, _ in calls]

    async def skip_logging(**_kwargs):
        return None

    monkeypatch.setattr("app.providers.food.swiggy.get_valid_access_token", get_token)
    monkeypatch.setattr(provider, "_open_session", open_session)
    monkeypatch.setattr(provider, "_run_tools", run_tools)
    monkeypatch.setattr(provider, "_log_call", skip_logging)

    async def _run_both():
        async with provider._session_scope("linked-user"):
            first = await provider._call_tools("linked-user", [("get_addresses", {"page": 1})])
            second = await provider._call_tools("linked-user", [("get_addresses", {"page": 2})])
            return first, second

    first, second = asyncio.run(_run_both())

    assert first[0].data == {"addresses": []} and second[0].data == {"addresses": []}
    assert observed["token_calls"] == [("linked-user", False)]
    assert observed["open_calls"] == [("linked-user", "decrypted-linked-token")]
    assert [calls for _, calls in observed["run_calls"]] == [
        [("get_addresses", {"page": 1})],
        [("get_addresses", {"page": 2})],
    ]


def test_call_tools_refreshes_token_once_and_replaces_mcp_session(tmp_path, monkeypatch) -> None:
    provider = SwiggyFoodProvider(make_settings(tmp_path), session_factory=object())
    observed: dict[str, Any] = {"token_calls": [], "open_tokens": []}

    class DummyStack:
        async def aclose(self):
            return None

    async def get_token(_session_factory, _settings, user_id, *, force_refresh=False):
        observed["token_calls"].append(force_refresh)
        return "refreshed-token" if force_refresh else "expired-token"

    async def open_session(user_id, token):
        observed["open_tokens"].append(token)
        return SimpleNamespace(
            user_id=user_id,
            token=token,
            session=None,
            available={"get_addresses"},
            responses=[],
            stack=DummyStack(),
        )

    async def run_tools(state, calls, *, tolerant):
        if state.token == "expired-token":
            raise AppError("SWIGGY_AUTH_EXPIRED", "Swiggy sign-in expired. Reconnect Swiggy.", 401)
        return [ToolOutput(name=name, data={"addresses": []}) for name, _ in calls]

    async def skip_logging(**_kwargs):
        return None

    monkeypatch.setattr("app.providers.food.swiggy.get_valid_access_token", get_token)
    monkeypatch.setattr(provider, "_open_session", open_session)
    monkeypatch.setattr(provider, "_run_tools", run_tools)
    monkeypatch.setattr(provider, "_log_call", skip_logging)

    result = asyncio.run(
        provider._call_tools("linked-user", [("get_addresses", {"page": 1})])
    )

    assert result[0].data == {"addresses": []}
    assert observed["token_calls"] == [False, True]
    assert observed["open_tokens"] == ["expired-token", "refreshed-token"]


def test_rate_limited_mcp_call_uses_response_status_and_retry_after(tmp_path) -> None:
    provider = SwiggyFoodProvider(make_settings(tmp_path), session_factory=None)
    http_client = SimpleNamespace(event_hooks={})
    responses: list[Any] = []
    provider._watch_responses(http_client, responses)
    hooks = http_client.event_hooks["response"]

    class FakeSession:
        async def call_tool(self, name, args):
            for hook in hooks:
                await hook(SimpleNamespace(status_code=429, headers={"retry-after": "45"}))
            raise RuntimeError("Server returned an error response")

    state = SimpleNamespace(
        user_id="u_live",
        token="token",
        session=FakeSession(),
        available={"get_addresses"},
        responses=responses,
        stack=None,
    )

    for tolerant in (False, True):
        responses.clear()
        with pytest.raises(AppError) as exc:
            asyncio.run(
                provider._run_tools(state, [("get_addresses", {})], tolerant=tolerant)
            )
        assert exc.value.code == "RATE_LIMITED"
        assert exc.value.status_code == 429
        assert exc.value.retryable is True
        assert exc.value.retry_after == 45
        assert "45 seconds" in exc.value.message


def test_rate_limited_jsonrpc_code_is_mapped_even_without_http_429(tmp_path) -> None:
    provider = SwiggyFoodProvider(make_settings(tmp_path), session_factory=None)

    class FakeRpcError(Exception):
        code = -32000

    class FakeSession:
        async def call_tool(self, name, args):
            raise FakeRpcError("Server returned an error response")

    state = SimpleNamespace(
        user_id="u_live",
        token="token",
        session=FakeSession(),
        available={"get_addresses"},
        responses=[],
        stack=None,
    )

    with pytest.raises(AppError) as exc:
        asyncio.run(provider._run_tools(state, [("get_addresses", {})], tolerant=False))
    assert exc.value.code == "RATE_LIMITED"
    assert exc.value.status_code == 429 and exc.value.retryable is True


def test_mcp_batch_reports_missing_server_capability(tmp_path, monkeypatch) -> None:
    provider = SwiggyFoodProvider(make_settings(tmp_path), session_factory=None)

    class AsyncContext:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    class FakeSession(AsyncContext):
        def __init__(self, *_args):
            pass

        async def initialize(self):
            return None

        async def list_tools(self, *, params=None):
            return SimpleNamespace(tools=[], next_cursor=None)

    def create_http(*, headers, timeout):
        return AsyncContext()

    @asynccontextmanager
    async def streamable(_url, *, http_client):
        yield "read", "write"

    monkeypatch.setattr(provider, "_sdk", lambda: (FakeSession, create_http, streamable))

    with pytest.raises(AppError) as exc:
        asyncio.run(provider._run_batch("oauth-token", [("get_addresses", {})], tolerant=False))
    assert exc.value.code == "MCP_CAPABILITY_UNAVAILABLE"
    assert "get_addresses" in exc.value.message


def test_rupees_rounds_up_to_preserve_strict_budget() -> None:
    assert SwiggyFoodProvider._rupees(120.01) == 121


def test_eta_range_uses_conservative_upper_bound() -> None:
    assert SwiggyFoodProvider._eta_minutes("25-35 mins") == 35


def test_cart_variants_uses_documented_formats() -> None:
    legacy = {
        "hasVariants": True,
        "variations": [{"id": "v1", "groupId": "g1", "default": 1, "inStock": 1}],
    }
    assert SwiggyFoodProvider._cart_variants(legacy) == {
        "variants": [{"variation_id": "v1", "group_id": "g1"}]
    }
    v2 = {
        "hasVariants": True,
        "variantsV2": [{"groupId": "g1", "variations": [{"id": "v2", "default": 1, "inStock": 1}]}],
    }
    assert SwiggyFoodProvider._cart_variants(v2) == {
        "variantsV2": [{"groupId": "g1", "variationId": "v2"}]
    }
    assert SwiggyFoodProvider._cart_variants({"hasVariants": False}) == {}
    assert SwiggyFoodProvider._cart_variants({"hasVariants": True}) is None
