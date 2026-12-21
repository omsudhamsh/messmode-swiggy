from __future__ import annotations

import io
from datetime import timedelta
from urllib.parse import parse_qsl, urlsplit

from PIL import Image
from sqlalchemy import func, select

from app.models.core import Hostel, User
from app.models.menu import Menu, MenuItem
from app.models.nudge import Nudge
from app.models.ops import JobRun, McpCall, OAuthState
from tests.conftest import (
    ADMIN_EMAIL,
    REP_EMAIL,
    TEST_CRON_SECRET,
    auth_headers,
    get_tonight,
    run_db,
    this_week,
    thursday,
)

SECRET = {"X-Cron-Secret": TEST_CRON_SECRET}


def _jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (250, 244, 234)).save(buf, format="JPEG")
    return buf.getvalue()


def _next_week_draft(next_week) -> list[dict]:
    dinners = [
        ("Karela Fry", "Dal Fry", "Mystery Xyz"),
        ("Chicken Curry", "Chapathi"),
        ("Veg Fried Rice", "Gobi Manchurian"),
        ("Sorakaya Curry", "Curd"),
        ("Paneer Butter Masala", "Rice"),
        ("Veg Dum Biryani", "Curd"),
        ("Mini Meals", "Curd"),
    ]
    items: list[dict] = [
        {
            "service_date": (next_week).isoformat(),
            "meal_slot": "lunch",
            "raw_text": "Daddojanam",
        }
    ]
    for offset, day_dishes in enumerate(dinners):
        for raw in day_dishes:
            items.append(
                {
                    "service_date": (next_week + timedelta(days=offset)).isoformat(),
                    "meal_slot": "dinner",
                    "raw_text": raw,
                }
            )
    return items


def test_rep_upload_review_publish_and_student_menu(client, tmp_path) -> None:
    student = auth_headers(client)
    rep = auth_headers(client, REP_EMAIL)

    forbidden = client.get("/v1/rep/menus", headers=student)
    assert forbidden.status_code == 403 and forbidden.json()["error"]["code"] == "FORBIDDEN"

    listed = client.get("/v1/rep/menus", headers=rep).json()["items"]
    assert len(listed) == 1 and listed[0]["status"] == "published" and listed[0]["item_count"] == 45

    next_week = this_week() + timedelta(days=7)
    jpeg = _jpeg_bytes()

    # Reject bad content types and unreadable images before any menu row is created.
    bad_type = client.post(
        "/v1/rep/menus",
        headers=rep,
        data={"week_start": next_week.isoformat()},
        files=[("photos", ("menu.txt", b"not an image", "text/plain"))],
    )
    assert bad_type.status_code == 422 and bad_type.json()["error"]["code"] == "VALIDATION_ERROR"
    unreadable = client.post(
        "/v1/rep/menus",
        headers=rep,
        data={"week_start": next_week.isoformat()},
        files=[("photos", ("menu.jpg", b"not really a jpeg", "image/jpeg"))],
    )
    assert unreadable.status_code == 422 and unreadable.json()["error"]["code"] == "VALIDATION_ERROR"

    uploaded = client.post(
        "/v1/rep/menus",
        headers=rep,
        data={"week_start": next_week.isoformat()},
        files=[
            ("photos", ("monday.jpg", jpeg, "image/jpeg")),
            ("photos", ("tuesday.jpg", jpeg, "image/jpeg")),
        ],
    )
    assert uploaded.status_code == 200, uploaded.text
    menu = uploaded.json()
    menu_id = menu["id"]
    assert menu["status"] == "review" and menu["week_start"] == next_week.isoformat()
    assert len(menu["photo_paths"]) == 2 and menu["ocr_available"] is False
    assert menu["ocr_note"] == "unavailable" and menu["items"] == []
    stored = list((tmp_path / "uploads").rglob("*.jpg"))
    assert len(stored) == 2

    # An incomplete week (missing Sunday dinner) cannot be published.
    draft_items = _next_week_draft(next_week)
    without_sunday = [
        item
        for item in draft_items
        if item["service_date"] != (next_week + timedelta(days=6)).isoformat()
    ]
    partial = client.put(f"/v1/rep/menus/{menu_id}", headers=rep, json={"items": without_sunday})
    assert partial.status_code == 200 and len(partial.json()["items"]) == len(without_sunday)
    incomplete = client.post(f"/v1/rep/menus/{menu_id}/publish", headers=rep)
    assert incomplete.status_code == 422 and incomplete.json()["error"]["code"] == "MENU_INCOMPLETE"
    assert "Sunday" in incomplete.json()["error"]["message"]

    # Draft validation: date outside the week and unknown dish ids are rejected.
    outside = dict(without_sunday[0], service_date=(next_week + timedelta(days=7)).isoformat())
    bad_date = client.put(f"/v1/rep/menus/{menu_id}", headers=rep, json={"items": [outside]})
    assert bad_date.status_code == 422 and bad_date.json()["error"]["code"] == "VALIDATION_ERROR"
    bad_dish = client.put(
        f"/v1/rep/menus/{menu_id}",
        headers=rep,
        json={"items": [dict(without_sunday[0], dish_id="d_not_real")]},
    )
    assert bad_dish.status_code == 422 and bad_dish.json()["error"]["code"] == "VALIDATION_ERROR"

    saved = client.put(f"/v1/rep/menus/{menu_id}", headers=rep, json={"items": draft_items})
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["status"] == "review" and len(body["items"]) == len(draft_items)

    by_raw = {(item["service_date"], item["meal_slot"], item["raw_text"]): item for item in body["items"]}

    def resolved(raw: str) -> tuple[str | None, str | None, float | None]:
        item = next(v for v in body["items"] if v["raw_text"] == raw)
        return item["dish_id"], item["dish_name"], item["confidence"]

    assert resolved("Daddojanam") == ("d_curd_rice", "Curd rice", 1.0)
    assert resolved("Karela Fry") == ("d_bitter_gourd_fry", "Bitter gourd fry", 1.0)
    assert resolved("Dal Fry") == ("d_plain_dal", "Plain dal", 1.0)
    assert resolved("Chicken Curry") == ("d_chicken_curry", "Chicken curry", 1.0)
    assert resolved("Chapathi") == ("d_chapati", "Chapati", 1.0)
    assert resolved("Veg Fried Rice") == ("d_fried_rice", "Fried rice", 1.0)
    assert resolved("Gobi Manchurian") == ("d_manchurian", "Manchurian", 1.0)
    assert resolved("Curd") == ("d_curd", "Curd", 1.0)
    assert resolved("Veg Dum Biryani") == ("d_veg_biryani", "Veg biryani", 1.0)
    assert resolved("Mini Meals") == ("d_mini_thali", "Mini thali", 1.0)
    mystery_id, mystery_name, mystery_conf = resolved("Mystery Xyz")
    assert mystery_id is None and mystery_name is None and (mystery_conf is None or mystery_conf < 0.88)
    sorakaya_id, sorakaya_name, _ = resolved("Sorakaya Curry")
    assert sorakaya_id == "d_gourd_pumpkin_curry" and sorakaya_name == "Gourd & pumpkin curry"
    assert by_raw[(next_week.isoformat(), "lunch", "Daddojanam")]["position"] == 0

    published = client.post(f"/v1/rep/menus/{menu_id}/publish", headers=rep)
    assert published.status_code == 200, published.text
    pub = published.json()
    assert pub["id"] == menu_id and pub["status"] == "published" and pub["published_at"] is not None

    # Published menus are immutable for reps.
    reupload = client.post(
        "/v1/rep/menus",
        headers=rep,
        data={"week_start": next_week.isoformat()},
        files=[("photos", ("monday.jpg", jpeg, "image/jpeg"))],
    )
    assert reupload.status_code == 409 and reupload.json()["error"]["code"] == "MENU_ALREADY_PUBLISHED"
    edit_published = client.put(f"/v1/rep/menus/{menu_id}", headers=rep, json={"items": draft_items})
    assert edit_published.status_code == 409 and edit_published.json()["error"]["code"] == "MENU_ALREADY_PUBLISHED"
    republish = client.post(f"/v1/rep/menus/{menu_id}/publish", headers=rep)
    assert republish.status_code == 409

    # Student sees the published week with alias-resolved names and disliked flags.
    week_view = client.get("/v1/menus/current", headers=student, params={"week_start": next_week.isoformat()})
    assert week_view.status_code == 200
    week_body = week_view.json()
    assert week_body["menu_id"] == menu_id and week_body["status"] == "published"
    assert len(week_body["days"]) == 7
    monday = week_body["days"][0]
    assert monday["date"] == next_week.isoformat() and monday["weekday"] == "Monday"
    lunch_dish = next(i for i in monday["lunch"] if i["raw_text"] == "Daddojanam")
    assert lunch_dish["dish_name"] == "Curd rice" and lunch_dish["disliked"] is False
    karela = next(i for i in monday["dinner"] if i["raw_text"] == "Karela Fry")
    assert karela["dish_id"] == "d_bitter_gourd_fry" and karela["disliked"] is True
    mystery = next(i for i in monday["dinner"] if i["raw_text"] == "Mystery Xyz")
    assert mystery["dish_id"] is None and mystery["disliked"] is False
    thursday_day = week_body["days"][3]
    sorakaya = next(i for i in thursday_day["dinner"] if i["raw_text"] == "Sorakaya Curry")
    assert sorakaya["dish_name"] == "Gourd & pumpkin curry" and sorakaya["disliked"] is True

    # Rep can reopen the saved menu and list shows both weeks.
    reopened = client.get(f"/v1/rep/menus/{menu_id}", headers=rep)
    assert reopened.status_code == 200 and len(reopened.json()["items"]) == len(draft_items)
    summaries = client.get("/v1/rep/menus", headers=rep).json()["items"]
    assert len(summaries) == 2 and summaries[0]["status"] == "published" and summaries[0]["item_count"] == len(draft_items)

    # Current-week endpoint still returns the seeded menu when no week_start is sent.
    current = client.get("/v1/menus/current", headers=student)
    assert current.status_code == 200 and current.json()["week_start"] == this_week().isoformat()
    assert len(current.json()["days"]) == 7
    no_hostel = auth_headers(client, "menu.no.hostel@cmrcet.demo")
    missing = client.get("/v1/menus/current", headers=no_hostel)
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"

    async def _db_state(db):
        menus = int((await db.execute(select(func.count()).select_from(Menu))).scalar_one())
        items = int((await db.execute(select(func.count()).select_from(MenuItem))).scalar_one())
        return menus, items

    assert run_db(client, _db_state) == (2, 45 + len(draft_items))


def test_rep_can_replace_published_seed_menu_with_campus_menu(client) -> None:
    rep = auth_headers(client, REP_EMAIL)
    jpeg = _jpeg_bytes()

    replaced = client.post(
        "/v1/rep/menus",
        headers=rep,
        data={"week_start": this_week().isoformat()},
        files=[("photos", ("cmr-menu.jpg", jpeg, "image/jpeg"))],
    )
    assert replaced.status_code == 200, replaced.text
    body = replaced.json()
    assert body["status"] == "review"
    assert body["week_start"] == this_week().isoformat()
    assert body["ocr_note"] == "unavailable"
    assert body["items"] == []


def test_rep_cannot_touch_another_hostels_menu(client) -> None:
    rep = auth_headers(client, REP_EMAIL)
    other_rep = auth_headers(client, "rep2@cmrcet.demo")

    async def _setup_other_hostel(db):
        db.add(Hostel(id="h_block_b", campus="CMRCET, Hyderabad", name="Block B", mess_close_time="20:00"))
        user = (await db.execute(select(User).where(User.email == "rep2@cmrcet.demo"))).scalar_one()
        user.role = "rep"
        user.hostel_id = "h_block_b"

    run_db(client, _setup_other_hostel)

    seed_menu_id = f"menu_h_block_a_{this_week().isoformat()}"
    assert client.get("/v1/rep/menus", headers=other_rep).json()["items"] == []
    assert client.get(f"/v1/rep/menus/{seed_menu_id}", headers=other_rep).status_code == 403
    assert client.put(f"/v1/rep/menus/{seed_menu_id}", headers=other_rep, json={"items": []}).status_code == 403
    assert client.post(f"/v1/rep/menus/{seed_menu_id}/publish", headers=other_rep).status_code == 403
    assert client.get(f"/v1/rep/menus/{seed_menu_id}", headers=rep).status_code == 200

    # Admin can list and open any hostel's menu.
    admin = auth_headers(client, ADMIN_EMAIL)
    assert len(client.get("/v1/rep/menus", headers=admin).json()["items"]) == 1
    assert client.get(f"/v1/rep/menus/{seed_menu_id}", headers=admin).status_code == 200


def test_admin_funnel_requires_admin_and_counts_pipeline(client) -> None:
    student = auth_headers(client)
    rep = auth_headers(client, REP_EMAIL)
    admin = auth_headers(client, ADMIN_EMAIL)

    for path in ("/v1/admin/funnel", "/v1/admin/job-runs", "/v1/admin/mcp-calls"):
        assert client.get(path, headers=student).status_code == 403
        assert client.get(path, headers=rep).status_code == 403

    thu = thursday()
    job = client.post("/internal/jobs/nudge", params={"date": thu.isoformat()}, headers=SECRET).json()
    nudged = job["stats"]["nudged"]

    night = get_tonight(client, student, day=thu, hour=18, minute=5)
    assert night["nudge_id"] is not None
    rec = night["recommendations"][0]
    intent = client.post("/v1/orders/prepare", headers=student, json={"recommendation_id": rec["id"]}).json()
    order = client.post("/v1/orders/confirm", headers=student, json={"intent_id": intent["intent_id"]}).json()
    feedback = client.post("/v1/feedback", headers=student, json={"nudge_id": night["nudge_id"], "response": "skipped"})
    assert feedback.status_code == 200

    resp = client.get("/v1/admin/funnel", headers=admin, params={"days": 30})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["days"] == 30
    assert [s["key"] for s in data["stages"]] == [
        "nudges_sent",
        "nudges_opened",
        "meals_viewed",
        "orders_placed",
        "feedback",
    ]
    stages = {s["key"]: s for s in data["stages"]}
    assert stages["nudges_sent"]["count"] == nudged
    assert stages["nudges_opened"]["count"] == 1
    assert stages["meals_viewed"]["count"] == 1
    assert stages["orders_placed"]["count"] == 1
    assert stages["feedback"]["count"] == 1
    assert stages["nudges_sent"]["conversion_from_previous"] is None
    assert stages["nudges_opened"]["conversion_from_previous"] == round(1 / nudged * 100, 1)
    assert stages["meals_viewed"]["conversion_from_previous"] == 100.0
    assert stages["orders_placed"]["conversion_from_previous"] == 100.0
    assert stages["feedback"]["conversion_from_previous"] == 100.0
    assert data["totals"] == {
        "students": 50,
        "treated": 43,
        "holdout": 7,
        "order_value_inr": order["total"],
    }

    runs = client.get("/v1/admin/job-runs", headers=admin).json()["items"]
    assert len(runs) == 1
    assert runs[0]["id"] == job["job_run_id"] and runs[0]["job"] == f"nudge:{thu.isoformat()}:dinner"
    assert runs[0]["status"] == "ok" and runs[0]["finished_at"] is not None
    assert runs[0]["stats"]["nudged"] == nudged and runs[0]["stats"]["trigger"] == "cron"

    assert client.get("/v1/admin/mcp-calls", headers=admin).json() == {"items": []}

    bad_days = client.get("/v1/admin/funnel", headers=admin, params={"days": 0})
    assert bad_days.status_code == 422 and bad_days.json()["error"]["code"] == "VALIDATION_ERROR"


def test_swiggy_oauth_start_callback_and_status(make_client) -> None:
    c = make_client(swiggy_client_id="test-client-id")
    headers = auth_headers(c)

    status = c.get("/v1/integrations/swiggy/status", headers=headers).json()
    assert status == {"linked": False, "status": None, "expires_at": None, "oauth_configured": True}

    started = c.get("/v1/integrations/swiggy/start", headers=headers, params={"return_to": "/activity"})
    assert started.status_code == 200
    url = started.json()["authorize_url"]
    assert url.startswith("https://mcp.swiggy.com/auth/authorize?")
    query = dict(parse_qsl(urlsplit(url).query))
    assert query["client_id"] == "test-client-id" and query["response_type"] == "code"
    assert query["redirect_uri"] == "http://localhost:8000/v1/integrations/swiggy/callback"
    assert query["scope"] == "mcp:tools" and query["code_challenge_method"] == "S256"
    assert len(query["code_challenge"]) >= 40 and query["state"]
    state = query["state"]

    async def _get_state(db, target: str):
        return await db.get(OAuthState, target)

    row = run_db(c, lambda db: _get_state(db, state))
    assert row is not None and row.user_id == "u_demo_aarav" and row.return_to == "/activity"
    assert row.verifier_enc and row.verifier_enc != query["code_challenge"]

    denied = c.get(
        "/v1/integrations/swiggy/callback",
        params={"state": state, "error": "access_denied"},
        follow_redirects=False,
    )
    assert denied.status_code == 302
    assert denied.headers["location"] == "http://localhost:5173/activity?swiggy=error"
    assert run_db(c, lambda db: _get_state(db, state)) is None

    unknown = c.get(
        "/v1/integrations/swiggy/callback",
        params={"state": "unknown-state", "code": "abc"},
        follow_redirects=False,
    )
    assert unknown.status_code == 302
    assert unknown.headers["location"] == "http://localhost:5173/profile?swiggy=error"

    # Unsafe return_to values are sanitized to /profile.
    unsafe_url = c.get(
        "/v1/integrations/swiggy/start", headers=headers, params={"return_to": "https://evil.example/steal"}
    ).json()["authorize_url"]
    unsafe_state = dict(parse_qsl(urlsplit(unsafe_url).query))["state"]
    unsafe_row = run_db(c, lambda db: _get_state(db, unsafe_state))
    assert unsafe_row.return_to == "/profile"

    unlinked = c.delete("/v1/integrations/swiggy", headers=headers)
    assert unlinked.status_code == 200 and unlinked.json()["ok"] is True


def test_swiggy_status_reports_oauth_ready_without_pinned_client_id(make_client) -> None:
    c = make_client(swiggy_client_id="")
    headers = auth_headers(c)

    status = c.get("/v1/integrations/swiggy/status", headers=headers)
    assert status.status_code == 200
    assert status.json() == {"linked": False, "status": None, "expires_at": None, "oauth_configured": True}


def test_swiggy_oauth_preserves_allowed_frontend_origin(make_client) -> None:
    c = make_client(swiggy_client_id="test-client-id")
    auth = auth_headers(c)
    headers = {**auth, "Origin": "http://127.0.0.1:5173"}

    started = c.get("/v1/integrations/swiggy/start", headers=headers, params={"return_to": "/profile"})
    assert started.status_code == 200
    state = dict(parse_qsl(urlsplit(started.json()["authorize_url"]).query))["state"]

    async def _get_state(db, target: str):
        return await db.get(OAuthState, target)

    row = run_db(c, lambda db: _get_state(db, state))
    assert row is not None and row.return_origin == "http://127.0.0.1:5173"

    denied = c.get(
        "/v1/integrations/swiggy/callback",
        params={"state": state, "error": "access_denied"},
        follow_redirects=False,
    )
    assert denied.status_code == 302
    assert denied.headers["location"] == "http://127.0.0.1:5173/profile?swiggy=error"

    # An origin outside the allowlist must fall back to WEB_BASE_URL (no open redirect).
    unsafe = c.get(
        "/v1/integrations/swiggy/start",
        headers={**auth, "Origin": "https://evil.example"},
        params={"return_to": "/profile"},
    )
    unsafe_state = dict(parse_qsl(urlsplit(unsafe.json()["authorize_url"]).query))["state"]
    unsafe_row = run_db(c, lambda db: _get_state(db, unsafe_state))
    assert unsafe_row is not None and unsafe_row.return_origin is None
    fallback = c.get(
        "/v1/integrations/swiggy/callback",
        params={"state": unsafe_state, "error": "access_denied"},
        follow_redirects=False,
    )
    assert fallback.headers["location"] == "http://localhost:5173/profile?swiggy=error"


def test_dev_run_nudge_and_reset_keep_tokens_valid(client) -> None:
    student = auth_headers(client)
    thu = thursday()

    ran = client.post("/v1/dev/run-nudge", headers=student, params={"date": thu.isoformat()})
    assert ran.status_code == 200, ran.text
    job = ran.json()
    assert job["job"] == f"nudge:{thu.isoformat()}:dinner" and job["status"] == "ok"
    assert job["stats"]["trigger"] == "dev" and job["stats"]["nudged"] >= 1

    night = get_tonight(client, student, day=thu, hour=18, minute=5)
    rec = night["recommendations"][0]
    intent = client.post("/v1/orders/prepare", headers=student, json={"recommendation_id": rec["id"]}).json()
    client.post("/v1/orders/confirm", headers=student, json={"intent_id": intent["intent_id"]})
    assert len(client.get("/v1/orders", headers=student).json()["items"]) == 1

    reset = client.post("/v1/dev/reset", headers=student)
    assert reset.status_code == 200, reset.text
    body = reset.json()
    assert body["week_start"] == this_week().isoformat()
    assert body["counts"]["users"] == 52 and body["counts"]["students"] == 50
    assert body["counts"]["dishes"] == 28 and body["counts"]["menus"] == 1 and body["counts"]["menu_items"] == 45

    # Seeded IDs are deterministic, so the existing dev token still resolves.
    me = client.get("/v1/me", headers=student).json()
    assert me["id"] == "u_demo_aarav" and me["onboarded"] is True
    assert client.get("/v1/orders", headers=student).json()["items"] == []
    assert client.get("/v1/notifications", headers=student).json() == {"items": [], "unread_count": 0}

    async def _counts(db):
        return {
            "nudges": int((await db.execute(select(func.count()).select_from(Nudge))).scalar_one()),
            "job_runs": int((await db.execute(select(func.count()).select_from(JobRun))).scalar_one()),
            "mcp_calls": int((await db.execute(select(func.count()).select_from(McpCall))).scalar_one()),
        }

    assert run_db(client, _counts) == {"nudges": 0, "job_runs": 0, "mcp_calls": 0}


def test_dev_endpoints_disabled_outside_demo_mode(make_client) -> None:
    c = make_client(demo_mode=False)
    headers = auth_headers(c)
    for path in ("/v1/dev/run-nudge", "/v1/dev/reset"):
        resp = c.post(path, headers=headers)
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "FORBIDDEN"
    unauth = c.post("/v1/dev/reset")
    assert unauth.status_code == 401
