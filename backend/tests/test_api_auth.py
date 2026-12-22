from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.models.core import AuthIdentity, User, UserDislike
from app.seed import seed_database
from tests.conftest import ADMIN_EMAIL, DEMO_EMAIL, REP_EMAIL, auth_headers, run_db


def test_health_ready_headers_and_error_envelope(client) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok" and body["provider"] == "mock" and body["env"] == "test"
    assert resp.headers["X-Request-ID"]
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["Referrer-Policy"] == "no-referrer"
    assert resp.headers["X-Frame-Options"] == "DENY"

    ready = client.get("/ready")
    assert ready.status_code == 200 and ready.json()["status"] == "ready"

    traced = client.get("/health", headers={"X-Request-ID": "trace-123"})
    assert traced.headers["X-Request-ID"] == "trace-123"

    missing = client.get("/v1/does-not-exist")
    assert missing.status_code == 404
    assert missing.json() == {
        "error": {
            "code": "NOT_FOUND",
            "message": "That endpoint doesn't exist.",
            "retryable": False,
        }
    }


def test_openapi_documents_core_routes(client) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    assert spec["info"]["title"] == "Mess Mode API"
    paths = spec["paths"]
    for path in (
        "/v1/tonight",
        "/v1/auth/dev-login",
        "/v1/auth/bootstrap",
        "/v1/colleges",
        "/v1/menus/current",
        "/v1/orders/prepare",
        "/v1/orders/confirm",
        "/v1/feedback",
        "/v1/notifications",
        "/v1/rep/menus",
        "/v1/rep/menus/{menu_id}/publish",
        "/v1/admin/funnel",
        "/v1/integrations/swiggy/status",
        "/internal/jobs/nudge",
        "/v1/dev/reset",
    ):
        assert path in paths, f"missing {path}"


@pytest.mark.parametrize(
    "path",
    [
        "/v1/me",
        "/v1/tonight",
        "/v1/menus/current",
        "/v1/orders",
        "/v1/notifications",
        "/v1/hostels",
        "/v1/rep/menus",
        "/v1/admin/funnel",
        "/v1/integrations/swiggy/status",
    ],
)
def test_protected_routes_require_a_bearer_token(client, path: str) -> None:
    resp = client.get(path)
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHENTICATED"

    bad = client.get(path, headers={"Authorization": "Bearer not-a-real-token"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "UNAUTHENTICATED"


def test_auth_config_and_dev_login_validation(client) -> None:
    assert client.get("/v1/auth/config").json() == {"auth_mode": "dev", "dev_login_enabled": True}

    bad_email = client.post("/v1/auth/dev-login", json={"email": "not-an-email"})
    assert bad_email.status_code == 422
    assert bad_email.json()["error"]["code"] == "VALIDATION_ERROR"


def test_dev_login_can_be_disabled(make_client) -> None:
    c = make_client(dev_auth_enabled=False)
    assert c.get("/v1/auth/config").json() == {"auth_mode": "dev", "dev_login_enabled": False}
    resp = c.post("/v1/auth/dev-login", json={"email": DEMO_EMAIL})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_seed_attaches_existing_dev_rep_account_to_campus(make_client) -> None:
    unseeded = make_client(seed=False)
    rep_headers = auth_headers(unseeded, REP_EMAIL)

    before_seed = unseeded.get("/v1/rep/menus", headers=rep_headers)
    assert before_seed.status_code == 403

    result = unseeded.portal.call(lambda: seed_database(unseeded.app.state.sessionmaker))
    assert result["hostels"] == 1
    menus = unseeded.get("/v1/rep/menus", headers=rep_headers)
    assert menus.status_code == 200 and len(menus.json()["items"]) == 1

    me = unseeded.get("/v1/me", headers=rep_headers).json()
    assert me["role"] == "rep" and me["hostel_id"] == "h_block_a"


def test_dev_login_bootstrap_and_full_onboarding_journey(client) -> None:
    headers = auth_headers(client, "new.student@cmrcet.demo", "New Student")
    me = client.get("/v1/me", headers=headers).json()
    assert me["role"] == "student" and me["onboarded"] is False and me["hostel_id"] is None
    assert me["display_name"] == "New Student" and me["diet"] == "any" and me["max_price"] == 120

    boot = client.post("/v1/auth/bootstrap", headers=headers).json()
    assert boot["onboarded"] is False and boot["next_step"] == "college"

    colleges = client.get(
        "/v1/colleges",
        headers=headers,
        params={"q": "CMR College of Engineering & Technology"},
    ).json()["items"]
    cmr = next(item for item in colleges if item["id"] == "aicte:1-46228238957")
    assert cmr["name"] == "CMR COLLEGE OF ENGINEERING & TECHNOLOGY"
    selected = client.patch("/v1/me", headers=headers, json={"college_id": cmr["id"]})
    assert selected.status_code == 200 and selected.json()["college_name"] == cmr["name"]
    assert client.post("/v1/auth/bootstrap", headers=headers).json()["next_step"] == "hostel"

    hostels = client.get("/v1/hostels", headers=headers).json()["items"]
    assert len(hostels) == 1
    hostel = hostels[0]
    assert hostel["id"] == "h_block_a" and hostel["name"] == "Block A" and hostel["mess_close_time"] == "22:00"
    assert "CMRCET" in hostel["campus"]

    # Completion is blocked until a hostel + at least 3 dislikes exist.
    resp = client.patch("/v1/me", headers=headers, json={"complete_onboarding": True})
    assert resp.status_code == 422 and resp.json()["error"]["code"] == "VALIDATION_ERROR"

    resp = client.patch("/v1/me", headers=headers, json={"hostel_id": "h_missing"})
    assert resp.status_code == 422 and resp.json()["error"]["code"] == "VALIDATION_ERROR"

    resp = client.patch("/v1/me", headers=headers, json={"hostel_id": hostel["id"]})
    assert resp.status_code == 200 and resp.json()["hostel_name"] == "Block A"
    assert client.post("/v1/auth/bootstrap", headers=headers).json()["next_step"] == "dislikes"

    short = client.put(
        "/v1/me/dislikes",
        headers=headers,
        json={"dish_ids": ["d_bitter_gourd_fry", "d_plain_dal"]},
    )
    assert short.status_code == 422 and short.json()["error"]["code"] == "VALIDATION_ERROR"

    saved = client.put(
        "/v1/me/dislikes",
        headers=headers,
        json={"dish_ids": ["d_bitter_gourd_fry", "d_plain_dal", "d_egg_curry"]},
    )
    assert saved.status_code == 200 and saved.json()["count"] == 3
    assert client.post("/v1/auth/bootstrap", headers=headers).json()["next_step"] == "budget"

    resp = client.patch(
        "/v1/me",
        headers=headers,
        json={
            "display_name": "  Riya  ",
            "diet": "veg",
            "max_price": 110,
            "avoid_repeats": True,
            "notify_opt_in": True,
            "complete_onboarding": True,
        },
    )
    assert resp.status_code == 200
    me = resp.json()
    assert me["onboarded"] is True and me["onboarded_at"] is not None
    assert me["display_name"] == "Riya" and me["diet"] == "veg" and me["max_price"] == 110
    assert me["avoid_repeats"] is True and me["notify_opt_in"] is True
    boot = client.post("/v1/auth/bootstrap", headers=headers).json()
    assert boot["onboarded"] is True and boot["next_step"] == "home"

    blank_name = client.patch("/v1/me", headers=headers, json={"display_name": "   "})
    assert blank_name.status_code == 422 and blank_name.json()["error"]["code"] == "VALIDATION_ERROR"

    # Profile edits after onboarding replace the dislike set with source=profile.
    updated = client.put(
        "/v1/me/dislikes",
        headers=headers,
        json={"dish_ids": ["d_ridge_gourd_curry", "d_mixed_veg_curry", "d_chicken_curry"]},
    )
    assert updated.status_code == 200
    assert [item["id"] for item in updated.json()["items"]] == [
        "d_chicken_curry",
        "d_mixed_veg_curry",
        "d_ridge_gourd_curry",
    ]

    async def _sources(db):
        return (
            await db.execute(select(UserDislike.source).where(UserDislike.user_id == me["id"]))
        ).scalars().all()

    assert set(run_db(client, _sources)) == {"profile"}

    unknown = client.put(
        "/v1/me/dislikes",
        headers=headers,
        json={"dish_ids": ["d_bitter_gourd_fry", "d_plain_dal", "d_not_real"]},
    )
    assert unknown.status_code == 422 and unknown.json()["error"]["code"] == "VALIDATION_ERROR"

    boot_again = client.post("/v1/auth/bootstrap", headers=headers).json()
    assert boot_again["user"]["id"] == me["id"] and boot_again["next_step"] == "home"


def test_college_search_and_invalid_selection(client) -> None:
    headers = auth_headers(client)
    assert client.get("/v1/colleges", headers=headers, params={"q": ""}).status_code == 422
    single_letter = client.get("/v1/colleges", headers=headers, params={"q": "C"})
    assert single_letter.status_code == 200
    assert 0 < len(single_letter.json()["items"]) <= 20

    response = client.get("/v1/colleges", headers=headers, params={"q": "CMR Engineering College"})
    assert response.status_code == 200
    assert any(item["name"] == "CMR ENGINEERING COLLEGE" for item in response.json()["items"])

    invalid = client.patch("/v1/me", headers=headers, json={"college_id": "not-a-college"})
    assert invalid.status_code == 422


def test_college_without_configured_mess_requires_a_hostel(client) -> None:
    headers = auth_headers(client, "student@unconfigured.edu.in")
    without_college = client.post("/v1/hostels", headers=headers, json={"name": "North Hostel"})
    assert without_college.status_code == 422
    assert client.get("/v1/hostels", headers=headers).json()["items"] == []

    colleges = client.get(
        "/v1/colleges",
        headers=headers,
        params={"q": "Government Polytechnic Diglipur"},
    ).json()["items"]
    college_id = next(item["id"] for item in colleges if item["name"] == "GOVERNMENT POLYTECHNIC DIGLIPUR")

    selected = client.patch("/v1/me", headers=headers, json={"college_id": college_id})
    assert selected.status_code == 200 and selected.json()["hostel_id"] is None
    assert selected.json()["college_id"] == college_id
    assert client.post("/v1/auth/bootstrap", headers=headers).json()["next_step"] == "hostel"
    assert client.get("/v1/hostels", headers=headers).json()["items"] == []

    dislikes = client.put(
        "/v1/me/dislikes",
        headers=headers,
        json={"dish_ids": ["d_bitter_gourd_fry", "d_plain_dal", "d_egg_curry"]},
    )
    assert dislikes.status_code == 200
    completed = client.patch(
        "/v1/me",
        headers=headers,
        json={"max_price": 120, "complete_onboarding": True},
    )
    assert completed.status_code == 422 and completed.json()["error"]["message"] == "Pick your hostel first."

    created = client.post("/v1/hostels", headers=headers, json={"name": "  North   Hostel  "})
    assert created.status_code == 201
    hostel = created.json()
    assert hostel["name"] == "North Hostel"
    assert hostel["campus"] == "GOVERNMENT POLYTECHNIC DIGLIPUR"
    assert hostel["mess_close_time"] in {"21:00", "22:00", "22:30"}
    assert client.post("/v1/auth/bootstrap", headers=headers).json()["next_step"] == "hostel"
    duplicate = client.post("/v1/hostels", headers=headers, json={"name": "north hostel"})
    assert duplicate.status_code == 201 and duplicate.json()["id"] == hostel["id"]
    assert duplicate.json()["mess_close_time"] == hostel["mess_close_time"]

    assigned = client.patch("/v1/me", headers=headers, json={"hostel_id": hostel["id"]})
    assert assigned.status_code == 200 and assigned.json()["hostel_name"] == "North Hostel"
    assert client.post("/v1/auth/bootstrap", headers=headers).json()["next_step"] == "budget"
    completed = client.patch(
        "/v1/me",
        headers=headers,
        json={"max_price": 120, "complete_onboarding": True},
    )
    assert completed.status_code == 200
    assert completed.json()["onboarded"] is True and completed.json()["hostel_id"] == hostel["id"]

    # Changing college clears the selected hostel and keeps hostel choices college-scoped.
    changed = client.patch("/v1/me", headers=headers, json={"college_id": "aicte:1-46228238957"})
    assert changed.status_code == 200 and changed.json()["hostel_id"] is None
    assert client.post("/v1/auth/bootstrap", headers=headers).json()["next_step"] == "hostel"
    cmr_hostel_id = client.get("/v1/hostels", headers=headers).json()["items"][0]["id"]
    back = client.patch("/v1/me", headers=headers, json={"college_id": college_id})
    assert back.status_code == 200 and back.json()["hostel_id"] is None
    assert [item["id"] for item in client.get("/v1/hostels", headers=headers).json()["items"]] == [
        hostel["id"]
    ]
    cross_college = client.patch("/v1/me", headers=headers, json={"hostel_id": cmr_hostel_id})
    assert cross_college.status_code == 422


def test_clerk_identity_links_verified_email_to_existing_user(make_client, monkeypatch) -> None:
    client = make_client(
        auth_mode="dual",
        clerk_issuer_url="https://messmode.clerk.accounts.dev",
    )
    async def setup_user():
        async with client.app.state.sessionmaker() as db:
            db.add(
                User(
                    id="preserved-user-id",
                    email="student@cmr.edu.in",
                    display_name="Existing Student",
                    role="student",
                    pilot_cohort="treated",
                )
            )
            await db.commit()

    client.portal.call(setup_user)

    async def fake_decode(_settings, _token):
        return {"iss": "https://messmode.clerk.accounts.dev", "sub": "user_clerk_123"}

    async def fake_clerk_identity(_settings, _subject):
        return "student@cmr.edu.in", "Existing Student"

    monkeypatch.setattr("app.api.auth.decode_access_token", fake_decode)
    monkeypatch.setattr("app.api.auth.verified_clerk_identity", fake_clerk_identity)
    monkeypatch.setattr("app.core.deps.decode_access_token", fake_decode)

    headers = {"Authorization": "Bearer verified-clerk-token"}
    bootstrap = client.post("/v1/auth/bootstrap", headers=headers)
    assert bootstrap.status_code == 200, bootstrap.text
    assert bootstrap.json()["user"]["id"] == "preserved-user-id"

    current = client.get("/v1/me", headers=headers)
    assert current.status_code == 200 and current.json()["id"] == "preserved-user-id"

    async def identities():
        async with client.app.state.sessionmaker() as db:
            return (
                await db.execute(
                    select(AuthIdentity).where(
                        AuthIdentity.provider == "clerk",
                        AuthIdentity.subject == "user_clerk_123",
                    )
                )
            ).scalar_one()

    identity = client.portal.call(identities)
    assert identity.user_id == "preserved-user-id"

    async def rejected_identity(_settings, _subject):
        return "student@gmail.com", "Personal Account"

    monkeypatch.setattr("app.api.auth.verified_clerk_identity", rejected_identity)
    rejected = client.post(
        "/v1/auth/bootstrap",
        headers={"Authorization": "Bearer another-clerk-token"},
    )
    assert rejected.status_code == 403


def test_dish_catalog_and_alias_search(client) -> None:
    headers = auth_headers(client)
    all_dishes = client.get("/v1/dishes", headers=headers).json()["items"]
    assert len(all_dishes) == 28
    assert all_dishes[0]["is_default_trigger"] is True  # default triggers sort first

    by_alias = client.get("/v1/dishes", headers=headers, params={"q": "karela"}).json()["items"]
    assert by_alias and by_alias[0]["id"] == "d_bitter_gourd_fry"

    by_vernacular = client.get("/v1/dishes", headers=headers, params={"q": "daddojanam"}).json()["items"]
    assert by_vernacular and by_vernacular[0]["id"] == "d_curd_rice"

    fuzzy = client.get("/v1/dishes", headers=headers, params={"q": "sorakaya"}).json()["items"]
    assert fuzzy and fuzzy[0]["id"] == "d_gourd_pumpkin_curry"

    miss = client.get("/v1/dishes", headers=headers, params={"q": "zzxq plop"}).json()["items"]
    assert miss == []


def test_roles_come_from_allowlists(client) -> None:
    rep_h = auth_headers(client, REP_EMAIL)
    rep = client.get("/v1/me", headers=rep_h).json()
    assert rep["role"] == "rep" and rep["id"] == "u_rep_meera" and rep["hostel_id"] == "h_block_a"

    other_rep_h = auth_headers(client, "rep@cmrcet.in")
    assert client.get("/v1/me", headers=other_rep_h).json()["role"] == "rep"

    admin_h = auth_headers(client, ADMIN_EMAIL)
    admin = client.get("/v1/me", headers=admin_h).json()
    assert admin["role"] == "admin" and admin["id"] == "u_admin_pilot"

    demo_h = auth_headers(client, DEMO_EMAIL)
    demo = client.get("/v1/me", headers=demo_h).json()
    assert demo["role"] == "student" and demo["id"] == "u_demo_aarav"
    assert demo["onboarded"] is True and demo["pilot_cohort"] == "treated"


def test_account_deletion_wipes_profile_and_session(client) -> None:
    headers = auth_headers(client, "delete.me@cmrcet.demo")
    me = client.get("/v1/me", headers=headers).json()

    async def _set_personal(db):
        user = await db.get(User, me["id"])
        user.hostel_id = "h_block_a"
        user.onboarded_at = user.created_at
        db.add(UserDislike(user_id=user.id, dish_id="d_bitter_gourd_fry", weight=1.0))

    run_db(client, _set_personal)
    assert client.get("/v1/me/dislikes", headers=headers).json()["count"] == 1

    deleted = client.delete("/v1/me", headers=headers)
    assert deleted.status_code == 200 and deleted.json()["ok"] is True

    gone = client.get("/v1/me", headers=headers)
    assert gone.status_code == 401 and gone.json()["error"]["code"] == "UNAUTHENTICATED"

    async def _remaining(db):
        users = (await db.execute(select(func.count()).select_from(User).where(User.email == "delete.me@cmrcet.demo"))).scalar_one()
        dislikes = (
            await db.execute(select(func.count()).select_from(UserDislike).where(UserDislike.user_id == me["id"]))
        ).scalar_one()
        return users, dislikes

    assert run_db(client, _remaining) == (0, 0)

    fresh_headers = auth_headers(client, "delete.me@cmrcet.demo")
    fresh = client.get("/v1/me", headers=fresh_headers).json()
    assert fresh["id"] != me["id"] and fresh["onboarded"] is False and fresh["hostel_id"] is None
