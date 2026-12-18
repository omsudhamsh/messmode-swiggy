from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from rapidfuzz import fuzz, process

DEFAULT_THRESHOLD = 88.0


def normalize_text(value: str) -> str:
    text = value.lower().strip()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def match_dish(
    raw_text: str,
    dishes: Iterable[Any],
    threshold: float = DEFAULT_THRESHOLD,
) -> tuple[str | None, float]:
    """Resolve a raw menu line to a canonical dish id.

    `dishes` items need `id`, `canonical_name` and `aliases` (object attrs or dicts).
    Returns (dish_id or None, score 0..100). An exact alias/canonical match returns 100.
    """
    query = normalize_text(raw_text)
    if not query:
        return None, 0.0

    choice_to_dish: dict[str, str] = {}
    choices: list[str] = []

    def add(choice: str, dish_id: str) -> None:
        key = normalize_text(choice)
        if not key:
            return
        if key not in choice_to_dish:
            choices.append(key)
        choice_to_dish[key] = dish_id

    for dish in dishes:
        if isinstance(dish, dict):
            dish_id, name, aliases = dish["id"], dish["canonical_name"], dish.get("aliases") or []
        else:
            dish_id, name, aliases = dish.id, dish.canonical_name, dish.aliases or []
        add(name, dish_id)
        for alias in aliases:
            if isinstance(alias, str):
                add(alias, dish_id)

    if not choices:
        return None, 0.0
    if query in choice_to_dish:
        return choice_to_dish[query], 100.0

    result = process.extractOne(query, choices, scorer=fuzz.token_set_ratio)
    if not result:
        return None, 0.0
    best_choice, score, _ = result
    if score < threshold:
        return None, float(score)
    return choice_to_dish[best_choice], float(score)
