from __future__ import annotations

from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import AppError


async def verified_clerk_identity(settings: Settings, subject: str) -> tuple[str, str | None]:
    if not settings.clerk_secret_key:
        raise AppError("AUTH_MISCONFIGURED", "CLERK_SECRET_KEY is not configured.", 500)

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
            response = await client.get(
                f"https://api.clerk.com/v1/users/{subject}",
                headers={"Authorization": f"Bearer {settings.clerk_secret_key}"},
            )
    except httpx.HTTPError as exc:
        raise AppError("AUTH_PROVIDER_ERROR", "Couldn't verify your Google account with Clerk.", 502) from exc

    if response.status_code == 404:
        raise AppError("UNAUTHENTICATED", "This sign-in account is no longer available.", 401)
    if response.status_code != 200:
        raise AppError("AUTH_PROVIDER_ERROR", "Clerk couldn't verify your sign-in. Try again shortly.", 502)

    try:
        profile: Any = response.json()
    except ValueError as exc:
        raise AppError("AUTH_PROVIDER_ERROR", "Clerk returned an invalid account response.", 502) from exc
    if not isinstance(profile, dict):
        raise AppError("AUTH_PROVIDER_ERROR", "Clerk returned an invalid account response.", 502)

    email_addresses = profile.get("email_addresses")
    primary_id = profile.get("primary_email_address_id")
    if not isinstance(email_addresses, list) or not isinstance(primary_id, str):
        raise AppError("UNAUTHENTICATED", "Your Google account has no verified email address.", 401)

    primary = next(
        (
            address
            for address in email_addresses
            if isinstance(address, dict) and address.get("id") == primary_id
        ),
        None,
    )
    verification = primary.get("verification") if isinstance(primary, dict) else None
    if (
        not isinstance(primary, dict)
        or not isinstance(primary.get("email_address"), str)
        or not isinstance(verification, dict)
        or verification.get("status") != "verified"
    ):
        raise AppError("UNAUTHENTICATED", "Your Google account email must be verified.", 401)

    primary_email = primary["email_address"].strip().lower()
    external_accounts = profile.get("external_accounts")
    google_linked = isinstance(external_accounts, list) and any(
        isinstance(account, dict)
        and account.get("provider") in {"oauth_google", "google"}
        and isinstance(account.get("email_address"), str)
        and account["email_address"].strip().lower() == primary_email
        for account in external_accounts
    )
    if not google_linked:
        raise AppError("FORBIDDEN", "Sign in with Google to continue.", 403)

    first_name = profile.get("first_name")
    last_name = profile.get("last_name")
    name_parts = [value.strip() for value in (first_name, last_name) if isinstance(value, str) and value.strip()]
    display_name = " ".join(name_parts) or None
    return primary_email, display_name
