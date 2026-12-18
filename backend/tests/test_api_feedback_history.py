from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utcnow_naive
from app.models.order import Feedback
from tests.conftest import ADMIN_EMAIL, auth_headers, get_tonight, run_db, this_week, thursday


def _send_nudge(client: TestClient, headers: dict[str, str], day: str) -> None:
    resp = client.post("/v1/dev/run-nudge", headers=headers, params={"date": day})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "ok"


def test_feedback_history_lists_skips_with_nudge_context(make_client) -> None:  # type: ignore[no-untyped-def]
    client: TestClient = make_client()
    headers = auth_headers(client)
    day = thursday(this_week())
    _send_nudge(client, headers, day.isoformat())
    tonight = get_tonight(client, headers, day=day)
    assert tonight["verdict"] == "skip"
    nudge_id = tonight["nudge_id"]
    assert nudge_id is not None

    resp = client.post(
        "/v1/feedback",
        headers=headers,
        json={"nudge_id": nudge_id, "response": "skipped", "reason": "Too spicy for me"},
    )
    assert resp.status_code == 200, resp.text

    history = client.get("/v1/feedback", headers=headers)
    assert history.status_code == 200, history.text
    items = history.json()["items"]
    assert len(items) == 1
    entry = items[0]
    assert entry["response"] == "skipped"
    assert entry["reason"] == "Too spicy for me"
    assert entry["nudge_id"] == nudge_id
    assert entry["service_date"] == thursday(this_week()).isoformat()
    assert entry["meal_slot"] == "dinner"
    assert entry["trigger_type"] in {"dislike", "repeat"}
    assert entry["id"]


def test_feedback_history_is_scoped_to_the_user(make_client) -> None:  # type: ignore[no-untyped-def]
    client: TestClient = make_client()
    headers = auth_headers(client)
    day = thursday(this_week())
    _send_nudge(client, headers, day.isoformat())
    tonight = get_tonight(client, headers, day=day)
    assert tonight["nudge_id"] is not None
    resp = client.post(
        "/v1/feedback",
        headers=headers,
        json={"nudge_id": tonight["nudge_id"], "response": "ate_mess"},
    )
    assert resp.status_code == 200, resp.text

    other = auth_headers(client, email="student01@cmrcet.demo")
    other_history = client.get("/v1/feedback", headers=other)
    assert other_history.status_code == 200, other_history.text
    assert other_history.json()["items"] == []

    admin = auth_headers(client, email=ADMIN_EMAIL)
    admin_history = client.get("/v1/feedback", headers=admin)
    assert admin_history.status_code == 200
    assert admin_history.json()["items"] == []


def test_feedback_history_empty_before_feedback(make_client) -> None:  # type: ignore[no-untyped-def]
    client: TestClient = make_client()
    headers = auth_headers(client)
    history = client.get("/v1/feedback", headers=headers)
    assert history.status_code == 200, history.text
    assert history.json() == {"items": []}


def test_feedback_history_requires_auth(client: TestClient) -> None:
    resp = client.get("/v1/feedback")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHENTICATED"


def test_feedback_history_newest_first(make_client) -> None:  # type: ignore[no-untyped-def]
    client: TestClient = make_client()
    headers = auth_headers(client)
    now = utcnow_naive()

    async def _add_valid(db: AsyncSession) -> None:
        db.add_all(
            [
                Feedback(
                    id="fb_older_test",
                    user_id="u_demo_aarav",
                    response="skipped",
                    created_at=now - timedelta(hours=2),
                ),
                Feedback(
                    id="fb_newer_test",
                    user_id="u_demo_aarav",
                    response="ate_mess",
                    created_at=now - timedelta(hours=1),
                ),
            ]
        )

    run_db(client, _add_valid)
    history = client.get("/v1/feedback", headers=headers)
    assert history.status_code == 200, history.text
    items = history.json()["items"]
    assert [item["id"] for item in items] == ["fb_newer_test", "fb_older_test"]
    assert items[0]["service_date"] is None
    assert items[0]["trigger_type"] is None


def test_feedback_history_respects_limit_bounds(make_client) -> None:  # type: ignore[no-untyped-def]
    client: TestClient = make_client()
    headers = auth_headers(client)
    assert client.get("/v1/feedback", headers=headers, params={"limit": 0}).status_code == 422
    assert client.get("/v1/feedback", headers=headers, params={"limit": 500}).status_code == 422
    assert client.get("/v1/feedback", headers=headers, params={"limit": 1}).status_code == 200
