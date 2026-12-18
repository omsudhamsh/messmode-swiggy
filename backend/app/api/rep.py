from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_db, rate_limit, require_rep
from app.core.errors import AppError
from app.core.time import monday_of, today_ist, utcnow_naive
from app.models.core import Dish, User
from app.models.menu import Menu, MenuItem
from app.schemas import (
    RepDraftPut,
    RepItemOut,
    RepMenuOut,
    RepMenusOut,
    RepMenuSummaryOut,
    RepPublishOut,
)
from app.services.canonicalize import match_dish
from app.services.events import record_event
from app.services.menus import WEEKDAY_NAMES
from app.services.ocr import extract_menu, ocr_available
from app.services.storage import ALLOWED_CONTENT_TYPES, MAX_IMAGES, MAX_UPLOAD_BYTES, store_menu_photo

router = APIRouter(prefix="/v1/rep", tags=["rep"])


def _require_hostel(user: User) -> str:
    if not user.hostel_id:
        raise AppError("FORBIDDEN", "Your rep account isn't assigned to a hostel yet.", 403)
    return user.hostel_id


def _check_access(user: User, menu: Menu) -> None:
    if user.role == "admin":
        return
    if menu.hostel_id != user.hostel_id:
        raise AppError("FORBIDDEN", "This menu belongs to another hostel.", 403)


async def _menu_out(db: AsyncSession, menu: Menu, settings: Settings) -> RepMenuOut:
    rows = (
        await db.execute(
            select(MenuItem, Dish)
            .outerjoin(Dish, MenuItem.dish_id == Dish.id)
            .where(MenuItem.menu_id == menu.id)
        )
    ).all()
    decorated = sorted(
        rows,
        key=lambda row: (
            row[0].service_date,
            0 if row[0].meal_slot == "lunch" else 1,
            row[0].position,
            row[0].created_at,
        ),
    )
    items = [
        RepItemOut(
            id=item.id,
            service_date=item.service_date,
            meal_slot=item.meal_slot,
            raw_text=item.raw_text,
            dish_id=item.dish_id,
            dish_name=dish.canonical_name if dish is not None else None,
            confidence=item.confidence,
            position=item.position,
        )
        for item, dish in decorated
    ]
    return RepMenuOut(
        id=menu.id,
        hostel_id=menu.hostel_id,
        week_start=menu.week_start,
        status=menu.status,
        photo_paths=list(menu.photo_paths or []),
        ocr_note=menu.ocr_note,
        ocr_available=ocr_available(settings),
        published_at=menu.published_at,
        items=items,
    )


async def _resolve_dishes(db: AsyncSession) -> list[Dish]:
    return list((await db.execute(select(Dish))).scalars().all())


@router.get("/menus", response_model=RepMenusOut)
async def list_rep_menus(
    user: User = Depends(require_rep), db: AsyncSession = Depends(get_db)
) -> RepMenusOut:
    query = select(Menu)
    if user.role == "admin" and not user.hostel_id:
        pass  # admins without a hostel see every hostel
    else:
        query = query.where(Menu.hostel_id == _require_hostel(user))
    menus = (await db.execute(query.order_by(Menu.week_start.desc()).limit(30))).scalars().all()
    counts: dict[str, int] = {}
    if menus:
        count_rows = (
            await db.execute(
                select(MenuItem.menu_id, func.count())
                .where(MenuItem.menu_id.in_([m.id for m in menus]))
                .group_by(MenuItem.menu_id)
            )
        ).all()
        counts = {str(mid): int(count) for mid, count in count_rows}
    items = [
        RepMenuSummaryOut(
            id=m.id,
            hostel_id=m.hostel_id,
            week_start=m.week_start,
            status=m.status,
            ocr_note=m.ocr_note,
            photo_count=len(m.photo_paths or []),
            item_count=counts.get(m.id, 0),
            published_at=m.published_at,
        )
        for m in menus
    ]
    return RepMenusOut(items=items)


@router.post("/menus", response_model=RepMenuOut)
async def upload_menu(
    photos: list[UploadFile] = File(...),
    week_start: date | None = Form(default=None),
    user: User = Depends(require_rep),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: None = Depends(rate_limit("rep_upload", 5, 60)),
) -> RepMenuOut:
    hostel_id = _require_hostel(user)
    if not (1 <= len(photos) <= MAX_IMAGES):
        raise AppError("VALIDATION_ERROR", f"Upload between 1 and {MAX_IMAGES} photos.", 422)
    normalized_week = monday_of(week_start or today_ist())

    existing = (
        await db.execute(
            select(Menu).where(Menu.hostel_id == hostel_id, Menu.week_start == normalized_week)
        )
    ).scalar_one_or_none()
    if existing is not None and existing.status == "published" and existing.ocr_note != "seeded":
        raise AppError("MENU_ALREADY_PUBLISHED", "That week's menu is already published.", 409)

    compressed_images: list[bytes] = []
    keys: list[str] = []
    for upload in photos:
        content_type = (upload.content_type or "").lower()
        if content_type and content_type not in ALLOWED_CONTENT_TYPES:
            raise AppError("VALIDATION_ERROR", "Photos must be JPEG, PNG, WebP or HEIC images.", 422)
        raw = await upload.read()
        await upload.close()
        if not raw:
            raise AppError("VALIDATION_ERROR", "One of the photos was empty.", 422)
        if len(raw) > MAX_UPLOAD_BYTES:
            raise AppError("VALIDATION_ERROR", "Each photo must be 8 MB or smaller.", 413)
        key, compressed = await store_menu_photo(settings, hostel_id, normalized_week.isoformat(), raw)
        keys.append(key)
        compressed_images.append(compressed)

    parsed, note = await extract_menu(settings, compressed_images, normalized_week)
    dishes = await _resolve_dishes(db)

    if existing is None:
        menu = Menu(
            hostel_id=hostel_id,
            week_start=normalized_week,
            status="review",
            photo_paths=keys,
            created_by=user.id,
            ocr_note=note,
        )
        db.add(menu)
        await db.flush()
    else:
        menu = existing
        menu.photo_paths = keys
        menu.status = "review"
        menu.ocr_note = note
        menu.created_by = user.id
        menu.published_at = None
        await db.execute(delete(MenuItem).where(MenuItem.menu_id == menu.id))

    positions: dict[tuple[date, str], int] = {}
    for parsed_item in parsed:
        key_pair = (parsed_item.service_date, parsed_item.meal_slot)
        position = positions.get(key_pair, 0)
        positions[key_pair] = position + 1
        dish_id, score = match_dish(parsed_item.raw_text, dishes)
        db.add(
            MenuItem(
                menu_id=menu.id,
                service_date=parsed_item.service_date,
                meal_slot=parsed_item.meal_slot,
                dish_id=dish_id,
                raw_text=parsed_item.raw_text[:255],
                confidence=round(score / 100.0, 3) if score > 0 else None,
                position=position,
            )
        )
    record_event(
        db,
        "menu_uploaded",
        user_id=user.id,
        props={
            "menu_id": menu.id,
            "week_start": normalized_week.isoformat(),
            "photos": len(keys),
            "ocr_note": note,
            "items": len(parsed),
        },
    )
    await db.commit()
    return await _menu_out(db, menu, settings)


@router.get("/menus/{menu_id}", response_model=RepMenuOut)
async def get_rep_menu(
    menu_id: str,
    user: User = Depends(require_rep),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RepMenuOut:
    menu = await db.get(Menu, menu_id)
    if menu is None:
        raise AppError("NOT_FOUND", "That menu doesn't exist.", 404)
    _check_access(user, menu)
    return await _menu_out(db, menu, settings)


@router.put("/menus/{menu_id}", response_model=RepMenuOut)
async def replace_rep_draft(
    menu_id: str,
    payload: RepDraftPut,
    user: User = Depends(require_rep),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RepMenuOut:
    menu = await db.get(Menu, menu_id)
    if menu is None:
        raise AppError("NOT_FOUND", "That menu doesn't exist.", 404)
    _check_access(user, menu)
    if menu.status == "published":
        raise AppError("MENU_ALREADY_PUBLISHED", "That week's menu is already published.", 409)
    if len(payload.items) > 300:
        raise AppError("VALIDATION_ERROR", "A weekly menu can't have more than 300 lines.", 422)

    week_end = menu.week_start + timedelta(days=6)
    dishes = await _resolve_dishes(db)
    known_ids = {d.id for d in dishes}
    for item in payload.items:
        if item.service_date < menu.week_start or item.service_date > week_end:
            raise AppError(
                "VALIDATION_ERROR",
                f"{item.service_date.isoformat()} is outside the selected week.",
                422,
            )
        if not item.raw_text.strip():
            raise AppError("VALIDATION_ERROR", "Dish lines can't be empty.", 422)
        if item.dish_id is not None and item.dish_id not in known_ids:
            raise AppError("VALIDATION_ERROR", f"Unknown dish id: {item.dish_id}", 422)

    await db.execute(delete(MenuItem).where(MenuItem.menu_id == menu.id))
    positions: dict[tuple[date, str], int] = {}
    for item in payload.items:
        key_pair = (item.service_date, item.meal_slot)
        position = positions.get(key_pair, 0)
        positions[key_pair] = position + 1
        raw = item.raw_text.strip()[:255]
        if item.dish_id is not None:
            dish_id: str | None = item.dish_id
            confidence: float | None = 1.0
        else:
            dish_id, score = match_dish(raw, dishes)
            confidence = round(score / 100.0, 3) if score > 0 else None
        db.add(
            MenuItem(
                menu_id=menu.id,
                service_date=item.service_date,
                meal_slot=item.meal_slot,
                raw_text=raw,
                dish_id=dish_id,
                confidence=confidence,
                position=position,
            )
        )
    menu.status = "review"
    menu.published_at = None
    await db.commit()
    return await _menu_out(db, menu, settings)


@router.post("/menus/{menu_id}/publish", response_model=RepPublishOut)
async def publish_rep_menu(
    menu_id: str,
    user: User = Depends(require_rep),
    db: AsyncSession = Depends(get_db),
) -> RepPublishOut:
    menu = await db.get(Menu, menu_id)
    if menu is None:
        raise AppError("NOT_FOUND", "That menu doesn't exist.", 404)
    _check_access(user, menu)
    if menu.status == "published":
        raise AppError("MENU_ALREADY_PUBLISHED", "That week's menu is already published.", 409)

    items = (
        await db.execute(select(MenuItem).where(MenuItem.menu_id == menu.id))
    ).scalars().all()
    dinner_dates = {
        item.service_date for item in items if item.meal_slot == "dinner" and item.raw_text.strip()
    }
    missing = [
        menu.week_start + timedelta(days=offset)
        for offset in range(7)
        if (menu.week_start + timedelta(days=offset)) not in dinner_dates
    ]
    if missing:
        names = ", ".join(f"{WEEKDAY_NAMES[d.weekday()]} ({d.strftime('%d %b')})" for d in missing)
        raise AppError("MENU_INCOMPLETE", f"Add at least one dinner dish for {names}.", 422)

    menu.status = "published"
    menu.published_at = utcnow_naive()
    if menu.ocr_note in (None, "", "unavailable", "empty"):
        menu.ocr_note = "manual"
    record_event(
        db,
        "menu_published",
        user_id=user.id,
        props={
            "menu_id": menu.id,
            "hostel_id": menu.hostel_id,
            "week_start": menu.week_start.isoformat(),
            "items": len(items),
        },
    )
    await db.commit()
    return RepPublishOut(id=menu.id, status=menu.status, published_at=menu.published_at)
