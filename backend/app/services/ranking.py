from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.providers.food.base import MealCandidate

ETA_BUFFER_MINUTES = 10
MIN_WINDOW_MINUTES = 10


@dataclass
class RankedMeal:
    candidate: MealCandidate
    rank_label: str  # cheapest | fastest | best_value
    arrives_by: str  # "HH:MM" in IST


@dataclass
class RankResult:
    meals: list[RankedMeal] = field(default_factory=list)
    note: str | None = None


def diet_allowed(candidate: MealCandidate, diet: str) -> bool:
    if diet.lower() == "veg":
        return candidate.diet.lower() == "veg"
    return True  # "any" and "nonveg" accept everything; veg-only is still available


def value_score(candidate: MealCandidate, ceiling: int, window_minutes: int) -> float:
    price_component = 1 - ((candidate.estimated_to_pay or candidate.price) / max(ceiling, 1))
    eta_component = 1 - (candidate.eta_min / max(window_minutes, 1))
    return (
        0.45 * ((candidate.rating or 0) / 5.0)
        + 0.35 * price_component
        + 0.20 * eta_component
    )


def rank_meals(
    candidates: list[MealCandidate],
    *,
    max_price: int,
    diet: str,
    window_minutes: int,
    now: datetime,
) -> RankResult:
    """Rank eligible meals into cheapest / fastest / best-value.

    Eligible meals have a verified estimated cart total within budget and an ETA
    at least 10 minutes before mess close. Unknown totals and over-budget meals are
    excluded rather than relaxing the user's cap.
    """
    if window_minutes <= MIN_WINDOW_MINUTES:
        return RankResult(meals=[], note="Mess closes in under 10 minutes — too late to order.")

    latest_eta = window_minutes - ETA_BUFFER_MINUTES
    seen: set[tuple[str, str]] = set()
    eligible: list[MealCandidate] = []
    for c in candidates:
        key = (c.restaurant_id, c.item_id)
        if key in seen:
            continue
        seen.add(key)
        if not diet_allowed(c, diet):
            continue
        if c.eta_min > latest_eta:
            continue
        eligible.append(c)

    if not eligible:
        return RankResult(meals=[], note="No meals can arrive before the mess closes.")

    unknown_total_count = sum(c.estimated_to_pay is None for c in eligible)
    pool = [c for c in eligible if c.estimated_to_pay is not None and c.estimated_to_pay <= max_price]
    if not pool:
        if unknown_total_count:
            return RankResult(
                meals=[],
                note="Delivery and tax totals aren't available to verify the all-in budget.",
            )
        return RankResult(
            meals=[],
            note=f"No meals for ₹{max_price} or less total can arrive before mess closes.",
        )

    note = None
    if len(pool) < 3:
        noun = "meal" if len(pool) == 1 else "meals"
        verb = "fits" if len(pool) == 1 else "fit"
        note = f"Only {len(pool)} {noun} {verb} the all-in budget."
    if unknown_total_count:
        note = (
            f"{note} " if note else ""
        ) + "Other options were excluded because delivery and tax totals aren't available."

    pool = sorted(pool, key=lambda c: (c.estimated_to_pay or 0, -(c.rating or 0), c.eta_min))

    picked: list[tuple[MealCandidate, str]] = []

    def take(item: MealCandidate | None, label: str) -> None:
        if item is not None:
            picked.append((item, label))
            pool.remove(item)

    if pool:
        take(min(pool, key=lambda c: (c.estimated_to_pay or 0, -(c.rating or 0), c.eta_min)), "cheapest")
    if pool:
        take(min(pool, key=lambda c: (c.eta_min, c.estimated_to_pay or 0, -(c.rating or 0))), "fastest")
    if pool:
        take(
            max(
                pool,
                key=lambda c: (
                    value_score(c, max_price, window_minutes),
                    -(c.estimated_to_pay or 0),
                    c.eta_min,
                ),
            ),
            "best_value",
        )

    meals = [
        RankedMeal(
            candidate=c,
            rank_label=label,
            arrives_by=(now + timedelta(minutes=c.eta_min)).strftime("%H:%M"),
        )
        for c, label in picked
    ]
    return RankResult(meals=meals, note=note)
