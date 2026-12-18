from __future__ import annotations

import asyncio
import io
import uuid
from pathlib import Path

import httpx
from PIL import Image, ImageOps

from app.core.config import Settings
from app.core.errors import AppError

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_IMAGES = 7
MAX_DIMENSION = 1600
JPEG_QUALITY = 80
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp", "image/heic", "image/heif"}


def compress_image(raw: bytes) -> bytes:
    """Validate and compress an upload to <=1600px JPEG q80. EXIF orientation is applied."""

    def _work() -> bytes:
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L") or img.mode == "L":
                img = img.convert("RGB")
            img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
            return out.getvalue()

    try:
        return _work()
    except Exception as exc:
        raise AppError("VALIDATION_ERROR", "One of the photos isn't a readable image.", 422) from exc


async def store_menu_photo(settings: Settings, hostel_id: str, week_start: str, data: bytes) -> tuple[str, bytes]:
    """Store a compressed menu photo; returns (storage_key, compressed_bytes)."""
    compressed = await asyncio.to_thread(compress_image, data)
    key = f"menus/{hostel_id}/{week_start}/{uuid.uuid4().hex}.jpg"

    if settings.storage_backend.lower() == "supabase":
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise AppError("STORAGE_MISCONFIGURED", "Supabase Storage is not configured.", 500)
        url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{settings.supabase_storage_bucket}/{key}"
        headers = {
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "apikey": settings.supabase_service_role_key,
            "Content-Type": "image/jpeg",
            "x-upsert": "true",
        }
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.post(url, content=compressed, headers=headers)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise AppError("STORAGE_ERROR", "Couldn't store the menu photo. Try again.", 502, retryable=True) from exc
        return key, compressed

    root = Path(settings.storage_dir).resolve()
    target = (root / key).resolve()
    if root not in target.parents:
        raise AppError("VALIDATION_ERROR", "Invalid storage path.", 422)
    await asyncio.to_thread(target.parent.mkdir, parents=True, exist_ok=True)
    await asyncio.to_thread(target.write_bytes, compressed)
    return key, compressed
