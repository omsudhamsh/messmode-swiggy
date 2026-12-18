from __future__ import annotations

from dataclasses import dataclass, field

from app.seed import DISHES
from app.services.canonicalize import match_dish, normalize_text


@dataclass
class DishStub:
    id: str
    canonical_name: str
    aliases: list[str] = field(default_factory=list)


DISHES_STUB = [DishStub(id=d[0], canonical_name=d[1], aliases=d[2]) for d in DISHES]


def test_normalize_text_handles_punctuation_ampersand_and_case() -> None:
    assert normalize_text("  Gourd & Pumpkin-Curry!! ") == "gourd and pumpkin curry"
    assert normalize_text("Daddojanam / Curd rice") == "daddojanam curd rice"
    assert normalize_text("   ") == ""


def test_exact_canonical_and_alias_match_score_100() -> None:
    assert match_dish("Bitter gourd fry", DISHES_STUB) == ("d_bitter_gourd_fry", 100.0)
    assert match_dish("KARELA", DISHES_STUB) == ("d_bitter_gourd_fry", 100.0)
    assert match_dish("beerakaya fry", DISHES_STUB) == ("d_bitter_gourd_fry", 100.0)
    assert match_dish("Daddojanam", DISHES_STUB) == ("d_curd_rice", 100.0)
    assert match_dish("Gourd and Pumpkin Curry", DISHES_STUB) == ("d_gourd_pumpkin_curry", 100.0)


def test_fuzzy_alias_resolution() -> None:
    dish_id, score = match_dish("Karela Fry (Home style)", DISHES_STUB)
    assert dish_id == "d_bitter_gourd_fry"
    assert score >= 88
    dish_id, score = match_dish("curd rice", DISHES_STUB)
    assert dish_id == "d_curd_rice"
    assert score >= 88
    dish_id, score = match_dish("Sorakaya curry", DISHES_STUB)
    assert dish_id == "d_gourd_pumpkin_curry"


def test_unknown_text_returns_none_with_low_score() -> None:
    dish_id, score = match_dish("Zzxq mystery special", DISHES_STUB)
    assert dish_id is None
    assert score < 88
    assert match_dish("   ", DISHES_STUB) == (None, 0.0)
    assert match_dish("karela", []) == (None, 0.0)


def test_dict_shaped_dishes_are_supported() -> None:
    dict_dishes = [{"id": "x", "canonical_name": "Paneer butter masala", "aliases": ["pbm"]}]
    assert match_dish("PBM", dict_dishes) == ("x", 100.0)
    assert match_dish("Paneer Butter Masala", dict_dishes) == ("x", 100.0)
