from __future__ import annotations

from app.services.matching import MenuDish, compute_match


def dish(dish_id: str | None, name: str, position: int = 0, *, staple: bool = False) -> MenuDish:
    return MenuDish(dish_id=dish_id, name=name, position=position, is_staple=staple)


def test_single_dislike_triggers_skip() -> None:
    result = compute_match(
        dislike_weights={"d1": 1.0},
        dinner_dishes=[dish("d1", "Bitter gourd fry", 0), dish("d2", "Rice", 1, staple=True)],
        week_counts={"d1": 1, "d2": 7},
        avoid_repeats=True,
    )
    assert result is not None
    assert result.trigger_type == "dislike"
    assert result.dish_ids == ["d1"]
    assert result.triggers[0].name == "Bitter gourd fry"
    assert result.reason == "Bitter gourd fry is on tonight's menu"


def test_multiple_dislikes_are_ordered_by_menu_position_and_deduped() -> None:
    result = compute_match(
        dislike_weights={"d_b": 1.0, "d_a": 0.5},
        dinner_dishes=[
            dish("d_b", "Ridge gourd curry", 0),
            dish("d_plain", "Plain dal", 1),
            dish("d_a", "Gourd & pumpkin curry", 2),
            dish("d_a", "Gourd & pumpkin curry", 3),
        ],
        week_counts={},
        avoid_repeats=False,
    )
    assert result is not None
    assert result.trigger_type == "dislike"
    assert result.dish_ids == ["d_b", "d_a"]
    assert result.reason == "Ridge gourd curry and 1 more dish you skip are on tonight's menu"


def test_zero_or_negative_dislike_weight_is_ignored() -> None:
    assert (
        compute_match(
            dislike_weights={"d1": 0.0, "d2": -0.5},
            dinner_dishes=[dish("d1", "A"), dish("d2", "B")],
            week_counts={},
            avoid_repeats=False,
        )
        is None
    )


def test_dislike_wins_over_repeat_and_repeat_dishes_are_still_listed() -> None:
    result = compute_match(
        dislike_weights={"d_a": 1.0},
        dinner_dishes=[dish("d_a", "Egg curry", 0), dish("d_fried", "Fried rice", 1)],
        week_counts={"d_a": 5, "d_fried": 2},
        avoid_repeats=True,
    )
    assert result is not None
    assert result.trigger_type == "dislike"
    assert result.dish_ids == ["d_a", "d_fried"]
    assert [(t.type, t.dish_id) for t in result.triggers] == [("dislike", "d_a"), ("repeat", "d_fried")]
    assert result.reason == "Egg curry is on tonight's menu"


def test_repeat_trigger_requires_opt_in_and_non_staple_dish() -> None:
    dishes = [
        dish("d_fried", "Fried rice", 0),
        dish("d_rice", "Rice", 1, staple=True),
        dish("d_curd", "Curd", 2, staple=True),
    ]
    counts = {"d_fried": 2, "d_rice": 7, "d_curd": 7}

    skipped = compute_match(dislike_weights={}, dinner_dishes=dishes, week_counts=counts, avoid_repeats=False)
    assert skipped is None

    triggered = compute_match(dislike_weights={}, dinner_dishes=dishes, week_counts=counts, avoid_repeats=True)
    assert triggered is not None
    assert triggered.trigger_type == "repeat"
    assert triggered.dish_ids == ["d_fried"]
    assert triggered.reason == "Fried rice is on the menu 2 times this week"

    once = compute_match(
        dislike_weights={}, dinner_dishes=dishes, week_counts={"d_fried": 1}, avoid_repeats=True
    )
    assert once is None


def test_repeat_uses_week_count_and_ignores_unresolved_dishes() -> None:
    result = compute_match(
        dislike_weights={},
        dinner_dishes=[dish(None, "Mystery dish", 0), dish("d_fried", "Fried rice", 1)],
        week_counts={"d_fried": 3},
        avoid_repeats=True,
    )
    assert result is not None
    assert result.reason == "Fried rice is on the menu 3 times this week"


def test_no_trigger_returns_none() -> None:
    assert (
        compute_match(
            dislike_weights={"d1": 1.0},
            dinner_dishes=[dish("d2", "Paneer butter masala", 0)],
            week_counts={"d2": 1, "d1": 4},
            avoid_repeats=True,
        )
        is None
    )
    assert (
        compute_match(dislike_weights={}, dinner_dishes=[], week_counts={}, avoid_repeats=True) is None
    )
