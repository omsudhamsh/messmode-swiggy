from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol

# Swiggy Builders Club v1 hard cap for a single cart.
CART_CAP_RUPEES = 1000


@dataclass
class MealCandidate:
    provider: str
    restaurant_id: str
    restaurant_name: str
    item_id: str
    item_name: str
    price: int
    eta_min: int
    rating: float | None
    estimated_to_pay: int | None = None
    diet: str = "veg"  # veg | nonveg | unknown
    deep_link: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class CartLine:
    name: str
    qty: int
    price: int


@dataclass
class Cart:
    provider: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartLine]
    item_total: int
    delivery_fee: int | None
    taxes: int | None
    to_pay: int
    eta_min: int
    address_label: str
    deep_link: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "restaurant_id": self.restaurant_id,
            "restaurant_name": self.restaurant_name,
            "items": [{"name": i.name, "qty": i.qty, "price": i.price} for i in self.items],
            "item_total": self.item_total,
            "delivery_fee": self.delivery_fee,
            "taxes": self.taxes,
            "to_pay": self.to_pay,
            "eta_min": self.eta_min,
            "address_label": self.address_label,
            "deep_link": self.deep_link,
            "raw": self.raw,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Cart:
        return cls(
            provider=data.get("provider", "mock"),
            restaurant_id=data.get("restaurant_id", ""),
            restaurant_name=data.get("restaurant_name", ""),
            items=[CartLine(**i) for i in data.get("items", [])],
            item_total=int(data.get("item_total", 0)),
            delivery_fee=(
                int(data["delivery_fee"]) if data.get("delivery_fee") is not None else None
            ),
            taxes=int(data["taxes"]) if data.get("taxes") is not None else None,
            to_pay=int(data.get("to_pay", 0)),
            eta_min=int(data.get("eta_min", 0)),
            address_label=data.get("address_label", ""),
            deep_link=data.get("deep_link"),
            raw=data.get("raw", {}),
        )


@dataclass
class PlacedOrder:
    provider: str
    provider_order_id: str
    status: str
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class MealQuery:
    service_date: date
    meal_slot: str = "dinner"
    max_price: int = 120
    diet: str = "any"
    window_minutes: int = 120


class FoodProvider(Protocol):
    name: str

    async def search_meals(self, user: Any, query: MealQuery) -> list[MealCandidate]: ...

    async def build_cart(self, user: Any, candidate: MealCandidate) -> Cart: ...

    async def place_order(
        self, user: Any, cart: Cart, payment_method: str, reference: str
    ) -> PlacedOrder: ...

    async def order_status(self, user: Any, provider_order_id: str) -> dict[str, Any] | None: ...
