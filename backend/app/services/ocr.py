from __future__ import annotations

import base64
import json
import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_MEAL_HEADERS = {"lunch": "lunch", "dinner": "dinner", "dinner:": "dinner"}


@dataclass
class ParsedMenuItem:
    service_date: date
    meal_slot: str  # lunch | dinner
    raw_text: str


def _rapidocr_importable() -> bool:
    try:
        import rapidocr_onnxruntime  # type: ignore[import-not-found]  # noqa: F401

        return True
    except Exception:
        return False


def ocr_available(settings: Settings) -> bool:
    return bool(settings.gemini_api_key) or _rapidocr_importable()


def _clean_text(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value)).strip(" -•·\t")
    return text[:200]


def _clean_items(raw_items: Any, limit: int = 40) -> list[str]:
    if not isinstance(raw_items, list):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in raw_items:
        if not isinstance(item, str):
            continue
        text = _clean_text(item)
        key = text.lower()
        if len(text) < 2 or key in seen:
            continue
        seen.add(key)
        out.append(text)
        if len(out) >= limit:
            break
    return out


def parse_gemini_week(text: str, week_start: date) -> list[ParsedMenuItem]:
    """Validate the model's JSON against the requested week. Raises ValueError on bad payloads."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    payload = json.loads(cleaned)
    if not isinstance(payload, dict) or not isinstance(payload.get("days"), list):
        raise ValueError("Missing days array")

    week_end = week_start + timedelta(days=6)
    items: list[ParsedMenuItem] = []
    seen: set[tuple[date, str, str]] = set()
    for day in payload["days"]:
        if not isinstance(day, dict):
            continue
        try:
            service_date = date.fromisoformat(str(day.get("date")))
        except ValueError:
            continue
        if service_date < week_start or service_date > week_end:
            continue
        for meal in day.get("meals") or []:
            if not isinstance(meal, dict):
                continue
            slot = str(meal.get("slot", "")).strip().lower()
            if slot not in ("lunch", "dinner"):
                continue
            for text_item in _clean_items(meal.get("items")):
                key = (service_date, slot, text_item.lower())
                if key in seen:
                    continue
                seen.add(key)
                items.append(ParsedMenuItem(service_date=service_date, meal_slot=slot, raw_text=text_item))
    items.sort(key=lambda i: (i.service_date, 0 if i.meal_slot == "lunch" else 1))
    return items


def _build_prompt(week_start: date) -> str:
    week_end = week_start + timedelta(days=6)
    lines = [
        "You extract a college hostel mess weekly menu from photos of the menu board or printed sheet.",
        f"The week runs Monday {week_start.isoformat()} to Sunday {week_end.isoformat()}.",
        (
            'Return ONLY JSON in this shape: {"days":[{"date":"YYYY-MM-DD",'
            '"meals":[{"slot":"lunch"|"dinner","items":["dish name", ...]}]}]}'
        ),
        "Rules:",
        f"- Use only dates from {week_start.isoformat()} to {week_end.isoformat()}.",
        "- Each day has at most one lunch and one dinner entry. Omit slots you cannot see.",
        "- items are individual dish names exactly as written (short, <=60 chars), one per array entry.",
        "- Do not invent dishes, prices or dates. If the image is unreadable, return {\"days\":[]}.",
    ]
    return "\n".join(lines)


async def _gemini_extract(settings: Settings, images: list[bytes], week_start: date) -> list[ParsedMenuItem]:
    parts: list[dict[str, Any]] = [{"text": _build_prompt(week_start)}]
    for raw in images:
        parts.append(
            {
                "inline_data": {
                    "mime_type": "image/jpeg",
                    "data": base64.b64encode(raw).decode("ascii"),
                }
            }
        )
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    url = GEMINI_ENDPOINT.format(model=settings.gemini_model)
    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post(url, params={"key": settings.gemini_api_key}, json=body)
        resp.raise_for_status()
        data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Gemini returned no candidates")
    content_parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(str(p.get("text", "")) for p in content_parts if isinstance(p, dict))
    if not text.strip():
        raise ValueError("Gemini returned no text")
    return parse_gemini_week(text, week_start)


def _rapidocr_extract_sync(images: list[bytes], week_start: date) -> list[ParsedMenuItem]:
    """Best-effort fallback: OCR raw lines and use weekday/lunch/dinner headers to place items.

    Installed only via requirements-ocr.txt; the rep can always type the week manually.
    """
    try:
        import io

        import numpy as np  # type: ignore[import-not-found]
        from PIL import Image
        from rapidocr_onnxruntime import RapidOCR  # type: ignore[import-not-found]

        engine = RapidOCR()
    except Exception:
        return []

    items: list[ParsedMenuItem] = []
    seen: set[tuple[date, str, str]] = set()
    current_date: date | None = None
    current_slot: str | None = None
    week_end = week_start + timedelta(days=6)

    for raw in images:
        try:
            with Image.open(io.BytesIO(raw)) as img:
                arr = np.array(img.convert("RGB"))
            result, _ = engine(arr)
        except Exception:
            continue
        for entry in result or []:
            try:
                text = _clean_text(entry[1])
            except Exception:
                continue
            if len(text) < 2:
                continue
            lowered = text.lower()
            for idx, name in enumerate(_WEEKDAYS):
                if re.search(rf"\b{name}\b", lowered):
                    day = week_start + timedelta(days=idx)
                    if day <= week_end:
                        current_date = day
                    break
            slot_found = None
            for header in ("lunch", "dinner"):
                if re.search(rf"\b{header}\b", lowered):
                    slot_found = _MEAL_HEADERS[header.strip()]
                    break
            if slot_found:
                current_slot = slot_found
                remainder = re.sub(r"(?i)\b(lunch|dinner)\b[:\-\s]*", "", text).strip()
                if len(remainder) < 2:
                    continue
                text = remainder
            if current_date is None or current_slot is None:
                continue
            # Skip lines that look like dates, headers, or the title of the board.
            if re.fullmatch(r"[\d\W]+", text) or re.search(r"(?i)\b(weekly menu|mess menu|menu)\b", text):
                continue
            key = (current_date, current_slot, text.lower())
            if key in seen:
                continue
            seen.add(key)
            items.append(ParsedMenuItem(service_date=current_date, meal_slot=current_slot, raw_text=text[:120]))
    items.sort(key=lambda i: (i.service_date, 0 if i.meal_slot == "lunch" else 1))
    return items


async def extract_menu(settings: Settings, images: list[bytes], week_start: date) -> tuple[list[ParsedMenuItem], str]:
    """Run Gemini → RapidOCR fallback → manual. Returns (items, ocr_note).

    ocr_note is one of: parsed | empty | unavailable.
    """
    if not images:
        return [], "unavailable"

    if settings.gemini_api_key:
        try:
            items = await _gemini_extract(settings, images, week_start)
            return items, ("parsed" if items else "empty")
        except Exception as exc:  # network, quota, parse errors all fall through
            logger.warning("Gemini OCR failed, falling back: %s", type(exc).__name__)

    try:
        import anyio

        items = await anyio.to_thread.run_sync(_rapidocr_extract_sync, images, week_start)
        if items:
            return items, "parsed"
    except Exception as exc:
        logger.warning("RapidOCR fallback failed: %s", type(exc).__name__)

    return [], "unavailable"
