from __future__ import annotations

from datetime import datetime, timedelta

from app.core.time import IST
from app.providers.food.base import MealCandidate
from app.services.ranking import MIN_WINDOW_MINUTES, rank_meals

NOW = datetime(2026, 12, 17, 18, 5, tzinfo=IST)


def meal(
    item_id: str,
    *,
    price: int,
    eta: int,
    rating: float | None = 4.2,
    diet: str = "veg",
    restaurant_id: str = "rest_1",
) -> MealCandidate:
    return MealCandidate(
        provider="mock",
        restaurant_id=restaurant_id,
        restaurant_name="Test Kitchen",
        item_id=item_id,
        item_name=item_id.replace("_", " ").title(),
        price=price,
        eta_min=eta,
        rating=rating,
        estimated_to_pay=price,
        diet=diet,
    )


def test_three_labels_are_distinct_and_arrival_uses_eta() -> None:
    candidates = [
        meal("fried_rice", price=99, eta=22, rating=4.2),
        meal("paneer_roll", price=115, eta=16, rating=4.3),
        meal("curd_combo", price=101, eta=36, rating=3.8),
        meal("mini_thali", price=109, eta=24, rating=4.6),
    ]
    result = rank_meals(candidates, max_price=120, diet="veg", window_minutes=85, now=NOW)
    assert result.note is None
    picks = [(m.rank_label, m.candidate.item_id) for m in result.meals]
    assert picks == [
        ("cheapest", "fried_rice"),
        ("fastest", "paneer_roll"),
        ("best_value", "mini_thali"),
    ]
    assert [m.arrives_by for m in result.meals] == ["18:27", "18:21", "18:29"]
    assert len({m.candidate.item_id for m in result.meals}) == 3


def test_eta_buffer_excludes_slow_meals() -> None:
    candidates = [
        meal("fast", price=90, eta=19),
        meal("too_slow", price=80, eta=21),
        meal("also_fast", price=100, eta=15),
    ]
    result = rank_meals(candidates, max_price=120, diet="veg", window_minutes=30, now=NOW)
    picked = {m.candidate.item_id for m in result.meals}
    assert "too_slow" not in picked
    assert picked == {"fast", "also_fast"}

    none = rank_meals(
        [meal("slow", price=90, eta=25)], max_price=120, diet="veg", window_minutes=30, now=NOW
    )
    assert none.meals == []
    assert none.note == "No meals can arrive before the mess closes."


def test_veg_diet_excludes_non_veg_and_dedupes_candidates() -> None:
    candidates = [
        meal("veg_meal", price=99, eta=20, diet="veg"),
        meal("chicken_meal", price=149, eta=18, diet="nonveg"),
        meal("veg_meal", price=89, eta=20, diet="veg"),
        meal("veg_two", price=105, eta=22, diet="veg"),
        meal("veg_three", price=110, eta=25, diet="veg"),
    ]
    result = rank_meals(candidates, max_price=120, diet="veg", window_minutes=85, now=NOW)
    ids = [m.candidate.item_id for m in result.meals]
    assert "chicken_meal" not in ids
    assert ids.count("veg_meal") == 1
    # First candidate for a (restaurant, item) key wins.
    cheapest = next(m for m in result.meals if m.rank_label == "cheapest")
    assert cheapest.candidate.price == 99

    any_diet = rank_meals(candidates, max_price=200, diet="any", window_minutes=85, now=NOW)
    assert "chicken_meal" in [m.candidate.item_id for m in any_diet.meals]


def test_all_in_budget_is_hard_and_never_relaxes() -> None:
    candidates = [
        meal("ninety_five", price=95, eta=20),
        meal("one_oh_eight", price=108, eta=22),
        meal("one_one_two", price=112, eta=24),
        meal("one_three_zero", price=130, eta=20),
        meal("one_four_zero", price=140, eta=20),
    ]
    result = rank_meals(candidates, max_price=100, diet="veg", window_minutes=90, now=NOW)
    assert result.note == "Only 1 meal fits the all-in budget."
    assert [m.candidate.price for m in result.meals] == [95]
    assert all(m.candidate.estimated_to_pay <= 100 for m in result.meals)


def test_no_meals_under_relaxed_ceiling_returns_note() -> None:
    result = rank_meals(
        [meal("pricey", price=200, eta=20)], max_price=100, diet="veg", window_minutes=90, now=NOW
    )
    assert result.meals == []
    assert result.note == "No meals for ₹100 or less total can arrive before mess closes."


def test_unknown_cart_totals_are_not_recommended_under_all_in_budget() -> None:
    candidate = meal("unknown_total", price=80, eta=20)
    candidate.estimated_to_pay = None

    result = rank_meals([candidate], max_price=120, diet="veg", window_minutes=90, now=NOW)

    assert result.meals == []
    assert result.note == "Delivery and tax totals aren't available to verify the all-in budget."


def test_missing_rating_does_not_break_ranking() -> None:
    candidate = meal("unrated", price=80, eta=20, rating=None)

    result = rank_meals([candidate], max_price=120, diet="veg", window_minutes=90, now=NOW)

    assert result.meals[0].candidate.rating is None


def test_three_strict_matches_do_not_relax_and_ignore_pricier_meals() -> None:
    candidates = [
        meal("a", price=90, eta=20, rating=4.0),
        meal("b", price=95, eta=18, rating=4.2),
        meal("c", price=100, eta=25, rating=4.5),
        meal("d", price=110, eta=15, rating=4.9),
    ]
    result = rank_meals(candidates, max_price=100, diet="veg", window_minutes=90, now=NOW)
    assert result.note is None
    assert all(m.candidate.price <= 100 for m in result.meals)
    ids = {m.candidate.item_id for m in result.meals}
    assert ids == {"a", "b", "c"}


def test_window_too_short_returns_empty_note() -> None:
    for window in (0, MIN_WINDOW_MINUTES):
        result = rank_meals(
            [meal("a", price=90, eta=5)], max_price=120, diet="veg", window_minutes=window, now=NOW
        )
        assert result.meals == []
        assert result.note == "Mess closes in under 10 minutes — too late to order."


def test_window_ignores_seconds_drift() -> None:
    # 18:05 + 16m = 18:21, independent of seconds in the anchor.
    later = NOW + timedelta(seconds=45)
    result = rank_meals(
        [meal("a", price=90, eta=16)], max_price=120, diet="veg", window_minutes=85, now=later
    )
    assert result.meals[0].arrives_by == "18:21"
