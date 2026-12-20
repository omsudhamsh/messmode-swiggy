from __future__ import annotations

import json
from functools import lru_cache
from heapq import nsmallest
from pathlib import Path
from typing import TypedDict


class CollegeRecord(TypedDict):
    id: str
    name: str
    address: str
    district: str
    state: str
    institution_type: str


_CATALOG = Path(__file__).resolve().parents[1] / "data" / "aicte_engineering_2026_2027.json"


@lru_cache(maxsize=1)
def all_colleges() -> tuple[CollegeRecord, ...]:
    payload = json.loads(_CATALOG.read_text(encoding="utf-8"))
    raw_records = payload.get("records") if isinstance(payload, dict) else None
    if not isinstance(raw_records, list):
        raise RuntimeError("The AICTE college catalog has no records list.")

    records: list[CollegeRecord] = []
    for row in raw_records:
        if not isinstance(row, dict):
            raise RuntimeError("The AICTE college catalog contains an invalid record.")
        college_id = row.get("id")
        name = row.get("name")
        address = row.get("address")
        district = row.get("district")
        state = row.get("state")
        institution_type = row.get("institution_type")
        if (
            not isinstance(college_id, str)
            or not isinstance(name, str)
            or not isinstance(address, str)
            or not isinstance(district, str)
            or not isinstance(state, str)
            or not isinstance(institution_type, str)
            or not college_id.strip()
            or not name.strip()
            or not state.strip()
        ):
            raise RuntimeError("The AICTE college catalog contains a record with missing fields.")
        records.append(
            {
                "id": college_id,
                "name": name,
                "address": address,
                "district": district,
                "state": state,
                "institution_type": institution_type,
            }
        )
    return tuple(records)


@lru_cache(maxsize=1)
def _college_by_id() -> dict[str, CollegeRecord]:
    return {college["id"]: college for college in all_colleges()}


@lru_cache(maxsize=1)
def _college_search_index() -> tuple[tuple[str, str, str, CollegeRecord], ...]:
    return tuple(
        (
            college["name"].casefold(),
            " ".join((college["name"], college["address"], college["district"], college["state"])).casefold(),
            college["state"].casefold(),
            college,
        )
        for college in all_colleges()
    )


@lru_cache(maxsize=1)
def _single_character_results() -> dict[str, tuple[CollegeRecord, ...]]:
    buckets: dict[str, list[tuple[int, str, str, CollegeRecord]]] = {}
    for name, searchable, state, college in _college_search_index():
        for character in set(searchable):
            if not character.isascii() or not character.isalnum():
                continue
            rank = 0 if name.startswith(character) else 1 if character in name else 2
            buckets.setdefault(character, []).append((rank, name, state, college))

    return {
        character: tuple(
            item[3]
            for item in nsmallest(50, matches, key=lambda result: result[:3])
        )
        for character, matches in buckets.items()
    }


def get_college(college_id: str | None) -> CollegeRecord | None:
    if not college_id:
        return None
    return _college_by_id().get(college_id)


def warm_college_search() -> None:
    _single_character_results()


def search_colleges(query: str, limit: int = 20) -> list[CollegeRecord]:
    normalized = query.strip().casefold()
    if not normalized:
        return []
    if len(normalized) == 1 and normalized.isascii() and normalized.isalnum() and limit <= 50:
        return list(_single_character_results().get(normalized, ())[:limit])

    matches: list[tuple[int, str, str, CollegeRecord]] = []
    for name, searchable, state, college in _college_search_index():
        if normalized in name:
            matches.append((0 if name.startswith(normalized) else 1, name, state, college))
        elif normalized in searchable:
            matches.append((2, name, state, college))

    best_matches = nsmallest(limit, matches, key=lambda result: result[:3])
    return [college for _, _, _, college in best_matches]
