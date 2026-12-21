from __future__ import annotations

import os
import sys
from contextlib import ExitStack
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import Settings  # noqa: E402
from app.core.time import IST, monday_of, today_ist  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed_database  # noqa: E402
from app.services.tonight import reset_swiggy_cooldown  # noqa: E402

TEST_CRON_SECRET = "test-cron-secret"
DEMO_EMAIL = "aarav@cmrcet.demo"
REP_EMAIL = "rep@cmrcet.demo"
ADMIN_EMAIL = "admin@cmrcet.demo"


def make_settings(tmp_path: Path, **overrides: object) -> Settings:
    db_path = (tmp_path / "test.db").as_posix()
    values: dict[str, object] = {
        "database_url": f"sqlite+aiosqlite:///{db_path}",
        "app_env": "test",
        "rate_limit_enabled": False,
        "auto_create_tables": True,
        "demo_mode": True,
        "auth_mode": "dev",
        "dev_auth_enabled": True,
        "internal_cron_secret": TEST_CRON_SECRET,
        "storage_dir": str(tmp_path / "uploads"),
        "food_provider": "mock",
        "admin_emails": ADMIN_EMAIL,
        "rep_emails": f"{REP_EMAIL},rep@cmrcet.in",
        "web_base_url": "http://localhost:5173",
        "swiggy_client_id": "",
        "gemini_api_key": "",
        "resend_api_key": "",
        "vapid_public_key": "",
        "vapid_private_key": "",
        "dev_jwt_secret": "test-secret-key-for-messmode-0123456789",
        "token_encryption_key": "",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.fixture(autouse=True)
def _clean_state() -> object:
    reset_swiggy_cooldown()
    yield
    reset_swiggy_cooldown()


@pytest.fixture
def make_client(tmp_path: Path) -> object:
    with ExitStack() as stack:

        def _factory(*, seed: bool = True, **overrides: object) -> TestClient:
            settings = make_settings(tmp_path, **overrides)
            app = create_app(settings)
            test_client = stack.enter_context(TestClient(app))
            if seed:
                test_client.portal.call(lambda: seed_database(app.state.sessionmaker, reset=True))
            return test_client

        yield _factory


@pytest.fixture
def client(make_client: object) -> TestClient:
    return make_client()  # type: ignore[operator]


def auth_headers(client: TestClient, email: str = DEMO_EMAIL, display_name: str | None = None) -> dict[str, str]:
    payload: dict[str, str] = {"email": email}
    if display_name:
        payload["display_name"] = display_name
    resp = client.post("/v1/auth/dev-login", json=payload)
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def this_week() -> date:
    return monday_of(today_ist())


def at_ist(day: date, hour: int, minute: int = 0) -> str:
    return datetime.combine(day, time(hour, minute), tzinfo=IST).isoformat()


def thursday(week: date | None = None) -> date:
    return (week or this_week()) + timedelta(days=3)


def friday(week: date | None = None) -> date:
    return (week or this_week()) + timedelta(days=4)


def run_db(client: TestClient, fn: object) -> object:
    """Run an async function against a fresh session and commit when it returns."""

    async def _runner() -> object:
        async with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
            result = await fn(db)  # type: ignore[operator]
            await db.commit()
            return result

    return client.portal.call(_runner)


def get_tonight(
    client: TestClient,
    headers: dict[str, str],
    *,
    day: date | None = None,
    hour: int = 18,
    minute: int = 5,
) -> dict:
    resp = client.get("/v1/tonight", headers=headers, params={"at": at_ist(day or thursday(), hour, minute)})
    assert resp.status_code == 200, resp.text
    return resp.json()


os.environ.setdefault("TZ", "Asia/Kolkata")
