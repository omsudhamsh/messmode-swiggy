from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.services.clerk_identity import verified_clerk_identity


def _profile(
    *,
    email: str = "student@cmr.edu.in",
    status: str = "verified",
    google_email: str | None = None,
) -> dict[str, Any]:
    return {
        "primary_email_address_id": "email_1",
        "email_addresses": [
            {
                "id": "email_1",
                "email_address": email,
                "verification": {"status": status},
            }
        ],
        "external_accounts": [
            {
                "provider": "oauth_google",
                "email_address": google_email or email,
            }
        ],
        "first_name": "Aarav",
        "last_name": "Rao",
    }


def _mock_clerk(monkeypatch: pytest.MonkeyPatch, responses: list[dict[str, Any]]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/users/user_123"
        assert request.headers["Authorization"] == "Bearer test-secret"
        return httpx.Response(200, json=responses[0])

    transport = httpx.MockTransport(handler)
    original_client = httpx.AsyncClient

    def client_factory(*, timeout: httpx.Timeout) -> httpx.AsyncClient:
        return original_client(transport=transport, timeout=timeout)

    monkeypatch.setattr("app.services.clerk_identity.httpx.AsyncClient", client_factory)


def test_clerk_identity_requires_verified_matching_google_email(monkeypatch) -> None:
    responses = [_profile()]
    _mock_clerk(monkeypatch, responses)
    settings = Settings(_env_file=None, clerk_secret_key="test-secret")
    email, name = asyncio.run(verified_clerk_identity(settings, "user_123"))
    assert (email, name) == ("student@cmr.edu.in", "Aarav Rao")

    responses[0] = _profile(google_email="different@cmr.edu.in")
    with pytest.raises(AppError) as unlinked:
        asyncio.run(verified_clerk_identity(settings, "user_123"))
    assert unlinked.value.code == "FORBIDDEN"

    responses[0] = _profile(status="unverified")
    with pytest.raises(AppError) as unverified:
        asyncio.run(verified_clerk_identity(settings, "user_123"))
    assert unverified.value.code == "UNAUTHENTICATED"
