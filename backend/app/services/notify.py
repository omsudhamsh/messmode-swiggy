from __future__ import annotations

import asyncio
import html
import json
import logging
from typing import Any

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)


def push_configured(settings: Settings) -> bool:
    return bool(settings.vapid_private_key and settings.vapid_public_key)


def _normalize_pem(value: str) -> str:
    return value.replace("\\n", "\n") if "\\n" in value else value


async def send_web_push(settings: Settings, sub: Any, payload: dict[str, Any]) -> tuple[bool, bool]:
    """Send one Web Push message. Returns (sent, stale) — stale means delete the subscription."""
    if not push_configured(settings):
        return False, False

    def _send() -> tuple[bool, bool]:
        try:
            from pywebpush import WebPushException, webpush
        except Exception:
            logger.warning("pywebpush is not installed; skipping push")
            return False, False
        try:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint,
                    "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                },
                data=json.dumps(payload),
                vapid_private_key=_normalize_pem(settings.vapid_private_key),
                vapid_claims={"sub": settings.vapid_subject},
                timeout=10,
            )
            return True, False
        except WebPushException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            logger.warning("Web push rejected with status %s", status)
            return False, status in (404, 410)
        except Exception as exc:
            logger.warning("Web push failed: %s", type(exc).__name__)
            return False, False

    try:
        return await asyncio.to_thread(_send)
    except Exception:
        return False, False


def nudge_email_html(title: str, body: str, url: str) -> str:
    wrap = "font-family:Inter,Arial,sans-serif;background:#FAF4EA;padding:32px;color:#17120E"
    card = (
        "max-width:520px;margin:0 auto;background:#FFFDF9;border:1px solid #E7DACA;"
        "border-radius:20px;padding:28px"
    )
    eyebrow = (
        "font-family:monospace;font-size:11px;letter-spacing:.12em;text-transform:uppercase;"
        "color:#EE5A12;margin:0 0 12px"
    )
    h1 = "font-size:24px;line-height:1.15;margin:0 0 12px"
    para = "font-size:15px;line-height:1.5;color:#4A4038;margin:0 0 22px"
    cta = (
        "display:inline-block;background:#EE5A12;color:#FFFDF9;text-decoration:none;"
        "padding:14px 22px;border-radius:14px;font-weight:600"
    )
    footnote = "font-size:12px;color:#8A7D70;margin:22px 0 0"
    safe_url = html.escape(url, quote=True)
    return (
        f'<div style="{wrap}"><div style="{card}">'
        f'<p style="{eyebrow}">Mess Mode · dinner nudge</p>'
        f'<h1 style="{h1}">{html.escape(title)}</h1>'
        f'<p style="{para}">{html.escape(body)}</p>'
        f'<a href="{safe_url}" style="{cta}">See tonight\'s picks</a>'
        f'<p style="{footnote}">Only sent when tonight\'s mess menu has a dish you skip.</p>'
        "</div></div>"
    )


async def send_email(settings: Settings, to_email: str, subject: str, html_body: str) -> bool:
    if not settings.resend_api_key:
        return False
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}", "Content-Type": "application/json"},
                json={"from": settings.email_from, "to": [to_email], "subject": subject, "html": html_body},
            )
        if resp.status_code >= 400:
            logger.warning("Resend rejected email with status %s", resp.status_code)
            return False
        return True
    except httpx.HTTPError as exc:
        logger.warning("Resend request failed: %s", type(exc).__name__)
        return False
