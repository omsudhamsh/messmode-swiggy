from __future__ import annotations

import asyncio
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
    provider = FakeSwiggy(
        settings,
        {"update_food_cart": cart_payload, "get_food_cart": cart_payload},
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
    get_call = next(args for name, args in provider.calls if name == "get_food_cart")
    assert get_call == {"addressId": "a1", "restaurantName": "Live Kitchen"}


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
        raw={"address_id": "a1"},
    )


def test_place_order_uses_payment_options_and_documented_arguments(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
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


def test_place_order_refuses_unavailable_cod(tmp_path) -> None:
    provider = FakeSwiggy(
        make_settings(tmp_path),
        {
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
