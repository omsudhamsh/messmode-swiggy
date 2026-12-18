from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.providers.food.base import Cart, CartLine, MealCandidate, MealQuery, PlacedOrder

_CATALOG_PATH = Path(__file__).with_name("mock_catalog.json")

# Demo-only fee keeps three seeded meal totals within the default ₹120 cap.
DELIVERY_FEE = 5
TAX_RATE = 0.05
ADDRESS_LABEL = "Hostel Block A, CMR Group of Institutions, Kandlakoya (demo address)"


def load_catalog() -> dict[str, Any]:
    return json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))


class MockFoodProvider:
    """Deterministic seeded catalog used for local dev, tests and the demo fallback."""

    name = "mock"

    def __init__(self, catalog: dict[str, Any] | None = None):
        self.catalog = catalog or load_catalog()

    def _meals(self) -> list[MealCandidate]:
        restaurants = self.catalog["restaurants"]
        out: list[MealCandidate] = []
        for meal in self.catalog["meals"]:
            rest = restaurants[meal["restaurant_id"]]
            out.append(
                MealCandidate(
                    provider=self.name,
                    restaurant_id=meal["restaurant_id"],
                    restaurant_name=rest["name"],
                    item_id=meal["id"],
                    item_name=meal["name"],
                    price=int(meal["price"]),
                    eta_min=int(meal["eta_min"]),
                    rating=float(meal["rating"]),
                    estimated_to_pay=(
                        int(meal["price"])
                        + DELIVERY_FEE
                        + round(int(meal["price"]) * TAX_RATE)
                    ),
                    diet=meal.get("diet", "veg"),
                    # Mock links never leave the app; the frontend treats them as in-app.
                    deep_link=None,
                    raw={"tags": meal.get("tags", []), "area": rest.get("area")},
                )
            )
        return out

    async def search_meals(self, user: Any, query: MealQuery) -> list[MealCandidate]:
        # Ranking applies budget, ETA and diet filters; the provider only returns the catalog.
        return self._meals()

    def _find(self, candidate: MealCandidate) -> MealCandidate:
        for meal in self._meals():
            if meal.item_id == candidate.item_id and meal.restaurant_id == candidate.restaurant_id:
                return meal
        raise LookupError(f"Unknown mock meal {candidate.item_id}")

    async def build_cart(self, user: Any, candidate: MealCandidate) -> Cart:
        meal = self._find(candidate)
        taxes = round(meal.price * TAX_RATE)
        delivery_fee = DELIVERY_FEE
        return Cart(
            provider=self.name,
            restaurant_id=meal.restaurant_id,
            restaurant_name=meal.restaurant_name,
            items=[CartLine(name=meal.item_name, qty=1, price=meal.price)],
            item_total=meal.price,
            delivery_fee=delivery_fee,
            taxes=taxes,
            to_pay=meal.price + delivery_fee + taxes,
            eta_min=meal.eta_min,
            address_label=ADDRESS_LABEL,
            deep_link=None,
            raw={"mock": True},
        )

    async def place_order(
        self, user: Any, cart: Cart, payment_method: str, reference: str
    ) -> PlacedOrder:
        order_id = f"MOCK-{reference[:8].upper()}"
        return PlacedOrder(
            provider=self.name,
            provider_order_id=order_id,
            status="placed",
            raw={
                "mock": True,
                "payment_method": payment_method,
                "order_id": order_id,
            },
        )

    async def order_status(self, user: Any, provider_order_id: str) -> dict[str, Any] | None:
        return {"order_id": provider_order_id, "status": "preparing", "eta_text": "Arriving soon"}
