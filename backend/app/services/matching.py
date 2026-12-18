from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class MenuDish:
    """A dish on a menu day. dish_id is None when OCR/canonicalisation could not resolve it."""

    dish_id: str | None
    name: str
    position: int = 0
    is_staple: bool = False


@dataclass(frozen=True)
class Trigger:
    type: str  # dislike | repeat
    dish_id: str
    name: str


@dataclass(frozen=True)
class MatchResult:
    triggers: list[Trigger] = field(default_factory=list)
    trigger_type: str = "dislike"
    reason: str = ""

    @property
    def dish_ids(self) -> list[str]:
        return [t.dish_id for t in self.triggers]


def _plural(n: int) -> str:
    return "dish" if n == 1 else "dishes"


def compute_match(
    *,
    dislike_weights: dict[str, float],
    dinner_dishes: list[MenuDish],
    week_counts: dict[str, int],
    avoid_repeats: bool,
) -> MatchResult | None:
    """Pure rule engine.

    R1 (dislike): a dinner dish is in the student's dislike set.
    R2 (repeat): the student avoids repeats and a non-staple dish appears >= 2 times
    on dinner menus this week (including tonight).

    Dislike triggers win over repeat triggers; both are deduped by dish.
    """
    ordered: list[MenuDish] = []
    seen: set[str] = set()
    for dish in sorted(dinner_dishes, key=lambda d: d.position):
        if dish.dish_id and dish.dish_id not in seen:
            ordered.append(dish)
            seen.add(dish.dish_id)

    dislike_triggers: list[Trigger] = []
    repeat_triggers: list[Trigger] = []
    for dish in ordered:
        assert dish.dish_id is not None
        weight = dislike_weights.get(dish.dish_id)
        if weight is not None and weight > 0:
            dislike_triggers.append(Trigger(type="dislike", dish_id=dish.dish_id, name=dish.name))
        elif avoid_repeats and not dish.is_staple and week_counts.get(dish.dish_id, 0) >= 2:
            repeat_triggers.append(Trigger(type="repeat", dish_id=dish.dish_id, name=dish.name))

    triggers = dislike_triggers + repeat_triggers
    if not triggers:
        return None

    if dislike_triggers:
        trigger_type = "dislike"
        if len(dislike_triggers) == 1:
            reason = f"{dislike_triggers[0].name} is on tonight's menu"
        else:
            extra = len(dislike_triggers) - 1
            reason = (
                f"{dislike_triggers[0].name} and {extra} more {_plural(extra)} "
                "you skip are on tonight's menu"
            )
    else:
        trigger_type = "repeat"
        first = repeat_triggers[0]
        count = week_counts.get(first.dish_id, 2)
        reason = f"{first.name} is on the menu {count} times this week"

    return MatchResult(triggers=triggers, trigger_type=trigger_type, reason=reason)
