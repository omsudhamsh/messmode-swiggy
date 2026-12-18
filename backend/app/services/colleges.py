from __future__ import annotations

import json
from functools import lru_cache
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


def get_college(college_id: str | None) -> CollegeRecord | None:
    if not college_id:
        return None
    return _college_by_id().get(college_id)


def search_colleges(query: str, limit: int = 20) -> list[CollegeRecord]:
    normalized = query.strip().casefold()
    if len(normalized) < 2:
        return []

    matches: list[tuple[int, CollegeRecord]] = []
    for college in all_colleges():
        name = college["name"].casefold()
        searchable = " ".join(
            (college["name"], college["address"], college["district"], college["state"])
        ).casefold()
        if normalized in name:
            matches.append((0 if name.startswith(normalized) else 1, college))
        elif normalized in searchable:
            matches.append((2, college))

    matches.sort(key=lambda result: (result[0], result[1]["name"].casefold(), result[1]["state"].casefold()))
    return [college for _, college in matches[:limit]]
