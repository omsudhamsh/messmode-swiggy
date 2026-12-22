from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from app.core.errors import AppError
from app.core.time import today_ist, utcnow_naive
from app.models.core import Hostel, User, UserDislike
from app.models.nudge import Nudge, Recommendation
from app.models.ops import Event, JobRun, PushSubscription, SwiggyLink
from app.providers.food.swiggy import SwiggyFoodProvider
from tests.conftest import (
    TEST_CRON_SECRET,
    auth_headers,
    friday,
    get_tonight,
    run_db,
    this_week,
    thursday,
)

SECRET = {"X-Cron-Secret": TEST_CRON_SECRET}


def test_tonight_skip_creates_draft_nudge_with_cached_mock_picks(client) -> None:
    thu = thursday()
    headers = auth_headers(client)

    body = get_tonight(client, headers, day=thu, hour=18, minute=5)
    assert body["date"] == thu.isoformat() and body["meal_slot"] == "dinner"
    assert body["service_status"] == "upcoming" and body["minutes_to_close"] == 235
    assert body["mess_close_at"] == "22:00" and body["menu_published"] is True
    assert body["verdict"] == "skip" and body["provider_mode"] == "mock"
    trigger = body["trigger"]
    assert trigger["type"] == "dislike"
    assert [d["id"] for d in trigger["dishes"]] == ["d_gourd_pumpkin_curry", "d_mixed_veg_curry"]
    assert [d["name"] for d in trigger["dishes"]] == ["Gourd & pumpkin curry", "Mixed veg curry"]
    assert trigger["reason"] == "Gourd & pumpkin curry and 1 more dish you skip are on tonight's menu"

    recs = body["recommendations"]
    assert [
        (r["rank"], r["item"], r["price"], r["estimated_total"], r["eta_min"], r["arrives_by"])
        for r in recs
    ] == [
        ("cheapest", "Fried Rice + Manchurian", 99, 109, 22, "18:27"),
        ("fastest", "Mini Thali + Curd Rice", 109, 119, 18, "18:23"),
        ("best_value", "Curd Rice + Lemon Rice Combo", 101, 111, 36, "18:41"),
    ]
    assert all(r["provider"] == "mock" and r["deep_link"] is None for r in recs)
    assert body["nudge_id"] is None and body["feedback_prompt"] is False and body["recommendations_note"] is None
    assert body["generated_at"].endswith("+05:30")

    async def _state(db):
        nudges = (await db.execute(select(Nudge))).scalars().all()
        recs_rows = (await db.execute(select(Recommendation))).scalars().all()
        viewed = (
            await db.execute(select(func.count()).select_from(Event).where(Event.name == "tonight_viewed"))
        ).scalar_one()
        return nudges, recs_rows, viewed

    nudges, recs_rows, viewed = run_db(client, _state)
    assert len(nudges) == 1 and nudges[0].status == "draft" and nudges[0].trigger_type == "dislike"
    assert nudges[0].trigger_dish_ids == ["d_gourd_pumpkin_curry", "d_mixed_veg_curry"]
    assert nudges[0].sent_at is None and nudges[0].recs_provider == "mock" and nudges[0].recs_batch
    assert len(recs_rows) == 3 and viewed == 1
    first_ids = [r["id"] for r in recs]

    again = get_tonight(client, headers, day=thu, hour=18, minute=30)
    assert [r["id"] for r in again["recommendations"]] == first_ids
    assert again["minutes_to_close"] == 210 and again["nudge_id"] is None

    nudges, recs_rows, viewed = run_db(client, _state)
    assert len(nudges) == 1 and len(recs_rows) == 3 and viewed == 2


def test_tonight_before_nudge_uses_90_minutes_before_dinner_as_eta_anchor(client) -> None:
    headers = auth_headers(client)
    body = get_tonight(client, headers, day=thursday(), hour=12, minute=0)

    assert body["recommendations"][0]["arrives_by"] == "17:52"
    assert all(r["estimated_total"] <= 120 for r in body["recommendations"])


def test_tonight_refreshes_cached_picks_after_all_in_budget_changes(client) -> None:
    headers = auth_headers(client)
    date = thursday()
    before = get_tonight(client, headers, day=date, hour=18, minute=5)
    assert len(before["recommendations"]) == 3

    updated = client.patch("/v1/me", headers=headers, json={"max_price": 110})
    assert updated.status_code == 200
    after = get_tonight(client, headers, day=date, hour=18, minute=5)

    assert after["recommendations"]
    assert all(r["estimated_total"] <= 110 for r in after["recommendations"])
    assert len(after["recommendations"]) == 1


def test_tonight_safe_when_no_dish_triggers(client) -> None:
    headers = auth_headers(client)
    resp = client.put(
        "/v1/me/dislikes",
        headers=headers,
        json={"dish_ids": ["d_paneer_butter_masala", "d_chicken_curry", "d_veg_biryani"]},
    )
    assert resp.status_code == 200
    assert client.patch("/v1/me", headers=headers, json={"avoid_repeats": False}).status_code == 200

    body = get_tonight(client, headers, day=thursday(), hour=18, minute=5)
    assert body["verdict"] == "safe"
    assert body["trigger"] is None
    assert body["recommendations"] == [] and body["nudge_id"] is None and body["feedback_prompt"] is False

    async def _counts(db):
        n = (await db.execute(select(func.count()).select_from(Nudge))).scalar_one()
        r = (await db.execute(select(func.count()).select_from(Recommendation))).scalar_one()
        return n, r

    assert run_db(client, _counts) == (0, 0)


def test_tonight_repeat_trigger_on_friday_and_dislike_priority(client) -> None:
    fri = friday()
    demo_headers = auth_headers(client)

    # Demo keeps their seeded dislikes, so Friday's Egg curry (dislike) outranks
    # Fried rice (repeat), though both are listed as trigger dishes.
    body = get_tonight(client, demo_headers, day=fri, hour=18, minute=5)
    assert body["verdict"] == "skip"
    assert body["trigger"]["type"] == "dislike"
    assert [d["name"] for d in body["trigger"]["dishes"]] == ["Egg curry", "Fried rice"]
    assert body["trigger"]["reason"] == "Egg curry is on tonight's menu"

    # A student without a Friday or Saturday dislike sees only the repeat rule.
    headers = auth_headers(client, "repeat.student@cmrcet.demo")
    client.put(
        "/v1/me/dislikes",
        headers=headers,
        json={"dish_ids": ["d_paneer_butter_masala", "d_veg_biryani", "d_bitter_gourd_fry"]},
    )
    client.patch(
        "/v1/me",
        headers=headers,
        json={
            "college_id": "aicte:1-46228238957",
            "hostel_id": "h_block_a",
            "avoid_repeats": True,
        },
    )
    body = get_tonight(client, headers, day=fri, hour=18, minute=5)
    assert body["verdict"] == "skip"
    assert body["trigger"]["type"] == "repeat"
    assert body["trigger"]["dishes"] == [{"id": "d_fried_rice", "name": "Fried rice"}]
    assert body["trigger"]["reason"] == "Fried rice is on the menu 2 times this week"

    client.patch("/v1/me", headers=headers, json={"avoid_repeats": False})
    body = get_tonight(client, headers, day=fri, hour=18, minute=6)
    assert body["verdict"] == "safe" and body["trigger"] is None

    # Staples (Rice, Curd, Chapati) never trigger the repeat rule on their own:
    # Saturday dinner is Chapati + Chicken curry (once) + Rice.
    client.patch("/v1/me", headers=headers, json={"avoid_repeats": True})
    saturday = this_week() + timedelta(days=5)
    body = get_tonight(client, headers, day=saturday, hour=18, minute=5)
    assert body["verdict"] == "safe" and body["trigger"] is None


def test_tonight_no_menu_future_week_and_without_hostel(client) -> None:
    headers = auth_headers(client)
    next_week_thu = thursday(this_week() + timedelta(days=7))
    body = get_tonight(client, headers, day=next_week_thu, hour=18, minute=5)
    assert body["verdict"] == "no_menu" and body["menu_published"] is False
    assert body["trigger"] is None and body["recommendations"] == [] and body["nudge_id"] is None
    assert body["service_status"] == "upcoming" and body["minutes_to_close"] == 235

    newbie = auth_headers(client, "no.hostel@cmrcet.demo")
    body = get_tonight(client, newbie, day=thursday(), hour=12, minute=0)
    assert body["verdict"] == "no_menu" and body["menu_published"] is False
    assert body["mess_close_at"] == "22:00" and body["minutes_to_close"] == 0
    assert body["recommendations_note"] == "Pick your hostel to see tonight's menu."
    assert body["feedback_prompt"] is False


def test_tonight_at_override_validation_and_demo_gate(client, make_client) -> None:
    headers = auth_headers(client)
    bad = client.get("/v1/tonight", headers=headers, params={"at": "not-a-timestamp"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "VALIDATION_ERROR"

    # Outside demo mode the at= override is ignored and today's date wins.
    c = make_client(demo_mode=False)
    h = auth_headers(c)
    last_week = (this_week() - timedelta(days=7)).isoformat()
    resp = c.get("/v1/tonight", headers=h, params={"at": f"{last_week}T18:05:00+05:30"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["date"] == today_ist().isoformat()
    assert body["menu_published"] is True


def test_tonight_at_override_requires_dev_auth(make_client) -> None:
    c = make_client(demo_mode=True, auth_mode="clerk")
    settings = c.app.state.settings
    last_week = (this_week() - timedelta(days=7)).isoformat()
    at = f"{last_week}T18:05:00+05:30"

    async def _load(db):
        from app.models.core import User
        from app.services.tonight import load_tonight

        user = await db.get(User, "u_demo_aarav")
        return await load_tonight(db, settings, user, at=at)

    night = run_db(c, _load)
    assert night.date.isoformat() == today_ist().isoformat()


def test_nudge_job_idempotent_holdout_and_sent_nudge_unlocks_tonight(client) -> None:
    thu = thursday()
    headers = auth_headers(client)

    before = get_tonight(client, headers, day=thu, hour=18, minute=2)
    assert before["nudge_id"] is None

    no_secret = client.post("/internal/jobs/nudge", params={"date": thu.isoformat()})
    assert no_secret.status_code == 403 and no_secret.json()["error"]["code"] == "FORBIDDEN"
    wrong_secret = client.post(
        "/internal/jobs/nudge", params={"date": thu.isoformat()}, headers={"X-Cron-Secret": "wrong"}
    )
    assert wrong_secret.status_code == 403

    first = client.post("/internal/jobs/nudge", params={"date": thu.isoformat()}, headers=SECRET)
    assert first.status_code == 200
    job = first.json()
    stats = job["stats"]
    assert job["status"] == "ok" and job["job"] == f"nudge:{thu.isoformat()}:dinner"
    assert job["date"] == thu.isoformat() and job["slot"] == "dinner"
    assert stats["trigger"] == "cron" and stats["eligible"] == 50 and stats["holdout"] == 7
    assert stats["nudged"] >= 1 and stats["already_nudged"] == 0 and stats["errors"] == 0
    assert (
        stats["nudged"]
        + stats["holdout"]
        + stats["unmatched"]
        + stats["insufficient_options"]
        + stats["menus_missing"]
        == stats["eligible"]
    )
    assert stats["push_sent"] == 0 and stats["email_sent"] == 0
    nudged_first = stats["nudged"]

    lunch = client.post(
        "/internal/jobs/nudge", params={"date": thu.isoformat(), "slot": "lunch"}, headers=SECRET
    )
    assert lunch.status_code == 422 and lunch.json()["error"]["code"] == "VALIDATION_ERROR"

    second = client.post("/internal/jobs/nudge", params={"date": thu.isoformat()}, headers=SECRET).json()
    stats2 = second["stats"]
    assert stats2["trigger"] == "cron" and stats2["nudged"] == 0
    assert stats2["already_nudged"] == nudged_first and stats2["holdout"] == 7

    async def _state(db):
        nudges = (await db.execute(select(Nudge))).scalars().all()
        sent_events = (
            await db.execute(select(func.count()).select_from(Event).where(Event.name == "nudge_sent"))
        ).scalar_one()
        holdout_events = (
            await db.execute(select(func.count()).select_from(Event).where(Event.name == "nudge_holdout"))
        ).scalar_one()
        job_runs = (await db.execute(select(func.count()).select_from(JobRun))).scalar_one()
        demo_nudges = (await db.execute(select(Nudge).where(Nudge.user_id == "u_demo_aarav"))).scalars().all()
        holdout_nudges = (
            await db.execute(
                select(func.count())
                .select_from(Nudge)
                .join(User, User.id == Nudge.user_id)
                .where(User.pilot_cohort == "holdout")
            )
        ).scalar_one()
        holdout_users = (
            await db.execute(
                select(func.count())
                .select_from(User)
                .where(User.role == "student", User.pilot_cohort == "holdout")
            )
        ).scalar_one()
        opened_events = (
            await db.execute(select(func.count()).select_from(Event).where(Event.name == "nudge_opened"))
        ).scalar_one()
        return (
            nudges,
            sent_events,
            holdout_events,
            job_runs,
            demo_nudges,
            holdout_nudges,
            holdout_users,
            opened_events,
        )

    (
        nudges,
        sent_events,
        holdout_events,
        job_runs,
        demo_nudges,
        holdout_nudges,
        holdout_users,
        opened_events,
    ) = run_db(client, _state)
    sent_nudges = [n for n in nudges if n.status == "sent"]
    assert len(sent_nudges) == nudged_first
    assert all(n.channel == "inapp" and n.sent_at is not None for n in sent_nudges)
    assert sent_events == nudged_first and holdout_events == 7 and job_runs == 2
    assert holdout_users == 7 and holdout_nudges == 0
    assert len(demo_nudges) == 1
    demo_nudge = demo_nudges[0]
    assert demo_nudge.status == "sent" and demo_nudge.trigger_type == "dislike"
    assert demo_nudge.title == "Tonight's mess has a dish you usually skip."
    assert demo_nudge.body == (
        "3 meals for ₹120 or less total can reach you before 10:00. Review the cart before ordering."
    )

    inbox = client.get("/v1/notifications", headers=headers).json()
    assert inbox["unread_count"] == 1 and len(inbox["items"]) == 1
    note = inbox["items"][0]
    assert note["id"] == demo_nudge.id and note["read"] is False and note["status"] == "sent"
    assert note["channel"] == "inapp" and note["trigger_type"] == "dislike" and note["title"] == demo_nudge.title

    other_headers = auth_headers(client, "student01@cmrcet.demo")
    foreign = client.post(f"/v1/notifications/{demo_nudge.id}/read", headers=other_headers)
    assert foreign.status_code == 404 and foreign.json()["error"]["code"] == "NOT_FOUND"

    marked = client.post(f"/v1/notifications/{demo_nudge.id}/read", headers=headers)
    assert marked.status_code == 200 and marked.json()["read"] is True
    assert client.get("/v1/notifications", headers=headers).json()["unread_count"] == 0

    opened = get_tonight(client, headers, day=thu, hour=18, minute=10)
    assert opened["nudge_id"] == demo_nudge.id and opened["feedback_prompt"] is False
    later = get_tonight(client, headers, day=thu, hour=18, minute=15)
    assert later["nudge_id"] == demo_nudge.id

    async def _opened(db):
        row = await db.get(Nudge, demo_nudge.id)
        events = (
            await db.execute(select(func.count()).select_from(Event).where(Event.name == "nudge_opened"))
        ).scalar_one()
        return row.opened_at, events

    opened_at, opened_events = run_db(client, _opened)
    assert opened_at is not None and opened_events == 1


def test_feedback_prompt_weights_idempotency_and_new_dislike(client) -> None:
    thu = thursday()
    fri = friday()
    headers = auth_headers(client)
    assert client.post("/internal/jobs/nudge", params={"date": thu.isoformat()}, headers=SECRET).status_code == 200

    night = get_tonight(client, headers, day=thu, hour=19, minute=50)
    assert night["feedback_prompt"] is True and night["nudge_id"] is not None
    nudge_id = night["nudge_id"]

    bad = client.post("/v1/feedback", headers=headers, json={"nudge_id": nudge_id, "response": "maybe"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "VALIDATION_ERROR"
    unknown = client.post("/v1/feedback", headers=headers, json={"nudge_id": "nope", "response": "skipped"})
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "NOT_FOUND"

    skipped = client.post(
        "/v1/feedback", headers=headers, json={"nudge_id": nudge_id, "response": "skipped"}
    )
    assert skipped.status_code == 200
    fb = skipped.json()
    assert fb["response"] == "skipped" and fb["nudge_id"] == nudge_id
    assert fb["weights_updated"] == 2
    assert fb["message"] == "Noted. We'll keep that in mind for next time."

    dup = client.post("/v1/feedback", headers=headers, json={"nudge_id": nudge_id, "response": "skipped"})
    assert dup.status_code == 200
    assert dup.json()["feedback_id"] == fb["feedback_id"]
    assert dup.json()["weights_updated"] == 0 and dup.json()["message"] == "Already noted — thanks!"

    async def _weights(db):
        rows = (
            await db.execute(
                select(UserDislike.dish_id, UserDislike.weight).where(UserDislike.user_id == "u_demo_aarav")
            )
        ).all()
        return dict(rows)

    weights = run_db(client, _weights)
    assert weights["d_gourd_pumpkin_curry"] == 1.5 and weights["d_mixed_veg_curry"] == 1.5
    assert weights["d_egg_curry"] == 1.0

    after_feedback = get_tonight(client, headers, day=thu, hour=19, minute=55)
    assert after_feedback["feedback_prompt"] is False

    # Friday: demo gets ate_mess -> existing dislike weight drops by 0.25, no new rows.
    assert client.post("/internal/jobs/nudge", params={"date": fri.isoformat()}, headers=SECRET).status_code == 200
    ate = client.post("/v1/feedback", headers=headers, json={"response": "ate_mess"})
    assert ate.status_code == 200
    ate_body = ate.json()
    assert ate_body["response"] == "ate_mess" and ate_body["weights_updated"] == 1
    assert ate_body["message"] == "Noted — we'll be more careful with that dish."
    weights = run_db(client, _weights)
    assert weights["d_egg_curry"] == 0.75 and weights["d_gourd_pumpkin_curry"] == 1.5
    assert "d_fried_rice" not in weights

    # student11 has no Friday dislike; their repeat trigger (Fried rice) becomes a new
    # low-weight dislike when they say they skipped it.
    s11_headers = auth_headers(client, "student11@cmrcet.demo")
    s11_fb = client.post("/v1/feedback", headers=s11_headers, json={"response": "skipped"})
    assert s11_fb.status_code == 200
    assert s11_fb.json()["weights_updated"] == 1
    assert s11_fb.json()["nudge_id"] is not None

    async def _s11(db):
        row = (
            await db.execute(
                select(UserDislike).where(
                    UserDislike.user_id == "u_student_11", UserDislike.dish_id == "d_fried_rice"
                )
            )
        ).scalar_one_or_none()
        friday_demo = (
            await db.execute(
                select(Nudge).where(
                    Nudge.user_id == "u_demo_aarav",
                    Nudge.service_date == fri,
                )
            )
        ).scalar_one()
        return (row.weight, row.source) if row else None, friday_demo.id

    s11_row, friday_demo_id = run_db(client, _s11)
    assert s11_row == (0.5, "feedback_skip")
    assert ate_body["nudge_id"] == friday_demo_id

    other = client.post("/v1/feedback", headers=s11_headers, json={"response": "other"})
    assert other.status_code == 200 and other.json()["message"] == "Already noted — thanks!"


def test_push_subscription_register_update_and_unsubscribe(client) -> None:
    headers = auth_headers(client)
    endpoint = "https://fcm.googleapis.com/fcm/send/abc123"
    payload = {"endpoint": endpoint, "keys": {"p256dh": "BPublicKeyValue", "auth": "authSecret"}}

    first = client.post("/v1/push/subscribe", headers=headers, json=payload)
    assert first.status_code == 200 and first.json() == {"subscribed": True}
    second = client.post("/v1/push/subscribe", headers=headers, json={**payload, "user_agent": "pytest"})
    assert second.status_code == 200

    async def _subs(db):
        return (await db.execute(select(PushSubscription))).scalars().all()

    subs = run_db(client, _subs)
    assert len(subs) == 1 and subs[0].endpoint == endpoint and subs[0].user_agent == "pytest"
    assert subs[0].user_id == "u_demo_aarav"

    insecure = client.post(
        "/v1/push/subscribe", headers=headers, json={**payload, "endpoint": "http://insecure.example/x"}
    )
    assert insecure.status_code == 422 and insecure.json()["error"]["code"] == "VALIDATION_ERROR"
    empty_key = client.post(
        "/v1/push/subscribe", headers=headers, json={"endpoint": endpoint, "keys": {"p256dh": "", "auth": "x"}}
    )
    assert empty_key.status_code == 422

    removed = client.request("DELETE", "/v1/push/subscribe", headers=headers, json={"endpoint": endpoint})
    assert removed.status_code == 200 and removed.json() == {"subscribed": False}
    assert run_db(client, _subs) == []

    missing = client.request("DELETE", "/v1/push/subscribe", headers=headers)
    assert missing.status_code == 422 and missing.json()["error"]["code"] == "VALIDATION_ERROR"


def test_swiggy_failure_shows_honest_empty_state_and_reuses_cached_note(make_client, monkeypatch) -> None:
    c = make_client(food_provider="swiggy")
    headers = auth_headers(c)

    async def _link(db):
        db.add(
            SwiggyLink(
                user_id="u_demo_aarav",
                access_token_enc="enc-access",
                refresh_token_enc="enc-refresh",
                expires_at=utcnow_naive() + timedelta(days=4),
                scope="mcp:tools",
                status="active",
            )
        )

    run_db(c, _link)
    status = c.get("/v1/integrations/swiggy/status", headers=headers).json()
    assert status["linked"] is True and status["status"] == "active"

    calls = {"count": 0}

    async def _boom(self, user, query):
        calls["count"] += 1
        raise AppError("MCP_TIMEOUT", "simulated Swiggy timeout", 504, retryable=True)

    monkeypatch.setattr(SwiggyFoodProvider, "search_meals", _boom)

    thu = thursday()
    body = get_tonight(c, headers, day=thu, hour=18, minute=5)
    assert body["verdict"] == "skip" and body["provider_mode"] == "swiggy"
    assert body["recommendations"] == []
    assert body["recommendations_note"] == "simulated Swiggy timeout"
    assert calls["count"] == 1

    cached = get_tonight(c, headers, day=thu, hour=18, minute=6)
    assert cached["recommendations"] == []
    assert cached["provider_mode"] == "swiggy"
    assert cached["recommendations_note"] == "simulated Swiggy timeout"
    assert calls["count"] == 1  # inside the cached empty batch: Swiggy is not hammered again

    async def _nudges(db):
        return (await db.execute(select(Nudge))).scalars().all()

    nudges = run_db(c, _nudges)
    assert len(nudges) == 1 and nudges[0].recs_provider == "swiggy" and nudges[0].recs_note


def test_swiggy_rate_limit_shows_honest_note_and_short_cache(make_client, monkeypatch) -> None:
    c = make_client(food_provider="swiggy")
    headers = auth_headers(c)

    async def _link(db):
        db.add(
            SwiggyLink(
                user_id="u_demo_aarav",
                access_token_enc="enc-access",
                refresh_token_enc="enc-refresh",
                expires_at=utcnow_naive() + timedelta(days=4),
                scope="mcp:tools",
                status="active",
            )
        )

    run_db(c, _link)
    calls = {"count": 0}
    message = "Swiggy is getting too many requests right now. Try again in 30 seconds."

    async def _limited(self, user, query):
        calls["count"] += 1
        raise AppError("RATE_LIMITED", message, 429, retryable=True, retry_after=30)

    monkeypatch.setattr(SwiggyFoodProvider, "search_meals", _limited)

    thu = thursday()
    body = get_tonight(c, headers, day=thu, hour=18, minute=5)
    assert body["recommendations"] == []
    assert body["recommendations_note"] == message
    assert calls["count"] == 1

    cached = get_tonight(c, headers, day=thu, hour=18, minute=6)
    assert cached["recommendations_note"] == message
    assert calls["count"] == 1

    async def _expiry(db):
        nudge = (
            await db.execute(
                select(Nudge).where(Nudge.user_id == "u_demo_aarav", Nudge.service_date == thu)
            )
        ).scalar_one()
        return nudge.recs_expires_at

    assert run_db(c, _expiry) <= utcnow_naive() + timedelta(minutes=2)


def test_auto_provider_uses_live_swiggy_for_linked_users(make_client, monkeypatch) -> None:
    c = make_client(food_provider="auto")
    headers = auth_headers(c)

    async def _link(db):
        db.add(
            SwiggyLink(
                user_id="u_demo_aarav",
                access_token_enc="enc-access",
                refresh_token_enc="enc-refresh",
                expires_at=utcnow_naive() + timedelta(days=4),
                scope="mcp:tools",
                status="active",
            )
        )

    run_db(c, _link)

    from app.providers.food.base import MealCandidate, MealQuery

    async def _live(self, user, query: MealQuery):
        assert isinstance(query, MealQuery)
        return [
            MealCandidate(
                provider="swiggy",
                restaurant_id="rest_live",
                restaurant_name="Live Kitchen",
                item_id="item_live",
                item_name="Live Veg Thali",
                price=85,
                eta_min=20,
                rating=4.4,
                estimated_to_pay=99,
                diet="veg",
                raw={"address_id": "addr_1"},
            )
        ]

    monkeypatch.setattr(SwiggyFoodProvider, "search_meals", _live)

    body = get_tonight(c, headers, day=thursday(), hour=18, minute=5)
    assert body["provider_mode"] == "swiggy"
    assert len(body["recommendations"]) == 1
    rec = body["recommendations"][0]
    assert rec["provider"] == "swiggy"
    assert rec["restaurant_name"] == "Live Kitchen"
    assert rec["item"] == "Live Veg Thali"
    assert rec["estimated_total"] == 99
    assert rec["price"] == 85


def test_linked_student_gets_live_swiggy_options_without_campus_menu(make_client, monkeypatch) -> None:
    c = make_client(food_provider="auto")
    headers = auth_headers(c)

    async def setup(db):
        hostel = await db.get(Hostel, "h_block_a")
        hostel.mess_close_time = "22:00"
        db.add(
            SwiggyLink(
                user_id="u_demo_aarav",
                access_token_enc="enc-access",
                refresh_token_enc="enc-refresh",
                expires_at=utcnow_naive() + timedelta(days=4),
                scope="mcp:tools",
                status="active",
            )
        )

    run_db(c, setup)

    from app.providers.food.base import MealCandidate, MealQuery

    async def live_search(self, user, query: MealQuery):
        assert query.max_price == user.max_price
        return [
            MealCandidate(
                provider="swiggy",
                restaurant_id="live_restaurant",
                restaurant_name="Live Kitchen",
                item_id="live_menu_item",
                item_name="Actual Swiggy Rice Bowl",
                price=100,
                eta_min=25,
                rating=4.4,
                estimated_to_pay=115,
            )
        ]

    monkeypatch.setattr(SwiggyFoodProvider, "search_meals", live_search)
    service_date = thursday(this_week() + timedelta(days=7))
    body = get_tonight(c, headers, day=service_date, hour=20, minute=0)

    assert body["verdict"] == "no_menu"
    assert body["menu_published"] is False
    assert body["mess_close_at"] == "22:00"
    assert body["provider_mode"] == "swiggy"
    assert body["recommendations"][0]["provider"] == "swiggy"
    assert body["recommendations"][0]["restaurant_name"] == "Live Kitchen"
    assert body["recommendations"][0]["item"] == "Actual Swiggy Rice Bowl"
    assert body["recommendations"][0]["estimated_total"] == 115
    assert "No campus mess menu is published" in body["recommendations_note"]

    async def get_browse_nudge(db):
        return (
            await db.execute(
                select(Nudge).where(
                    Nudge.user_id == "u_demo_aarav",
                    Nudge.service_date == service_date,
                )
            )
        ).scalar_one()

    browse_nudge = run_db(c, get_browse_nudge)
    assert browse_nudge.menu_id is None
    assert browse_nudge.status == "draft"
