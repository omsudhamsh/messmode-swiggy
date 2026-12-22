from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from app.models.core import User
from app.models.menu import Menu, MenuItem
from app.seed import seed_database
from tests.conftest import (
    DEMO_EMAIL,
    auth_headers,
    get_tonight,
    run_db,
    this_week,
)


def test_ensure_current_week_adds_only_the_missing_menu_and_preserves_data(make_client) -> None:
    c = make_client(seed=False)
    previous_week = this_week() - timedelta(days=7)
    first = c.portal.call(
        lambda: seed_database(c.app.state.sessionmaker, week_start=previous_week)
    )
    assert first["menus"] == 1 and first["menu_items"] == 45

    # A real account and its profile changes must survive a weekly menu refresh.
    keep_headers = auth_headers(c, "keep.me@cmrcet.ac.in", "Keep Me")
    updated = c.patch(
        "/v1/me",
        headers=keep_headers,
        json={
            "college_id": "aicte:1-46228238957",
            "hostel_id": "h_block_a",
            "display_name": "Keep Me",
            "diet": "veg",
            "max_price": 99,
        },
    )
    assert updated.status_code == 200

    refreshed = c.portal.call(
        lambda: seed_database(c.app.state.sessionmaker, ensure_current_week=True)
    )
    assert refreshed["menus"] == 1
    assert refreshed["menu_items"] == 45
    assert refreshed["skipped"] == 0

    me = c.get("/v1/me", headers=keep_headers).json()
    assert me["display_name"] == "Keep Me"
    assert me["hostel_id"] == "h_block_a"
    assert me["diet"] == "veg" and me["max_price"] == 99

    async def _menu_summary(db):
        menus = (
            await db.execute(select(Menu).order_by(Menu.week_start.asc()))
        ).scalars().all()
        item_count = int((await db.execute(select(func.count()).select_from(MenuItem))).scalar_one())
        user_count = int((await db.execute(select(func.count()).select_from(User))).scalar_one())
        return [(m.id, m.week_start, m.status) for m in menus], item_count, user_count

    menus, item_count, user_count = run_db(c, _menu_summary)
    assert len(menus) == 2
    assert menus[0][1] == previous_week
    assert menus[1] == (f"menu_h_block_a_{this_week().isoformat()}", this_week(), "published")
    assert item_count == 90
    assert user_count == 53  # 49 seeded classmates + demo + rep + admin + one real account

    # Tonight's menu lookup now finds the published current-week menu and recommendations work.
    tonight = get_tonight(c, auth_headers(c, DEMO_EMAIL))
    assert tonight["menu_published"] is True
    assert tonight["verdict"] in ("skip", "safe")
    assert len(tonight["recommendations"]) >= 1

    # Re-running the refresh is a no-op and never duplicates menu rows.
    again = c.portal.call(
        lambda: seed_database(
            c.app.state.sessionmaker, ensure_current_week=True, week_start=this_week()
        )
    )
    assert again["skipped"] == 1 and again["menus"] == 0
    _, item_count_after, _ = run_db(c, _menu_summary)
    assert item_count_after == item_count


def test_ensure_current_week_does_not_overwrite_an_existing_week_menu(make_client) -> None:
    c = make_client(seed=False)
    previous_week = this_week() - timedelta(days=7)
    c.portal.call(lambda: seed_database(c.app.state.sessionmaker, week_start=previous_week))

    async def _precreate_menu(db):
        db.add(
            Menu(
                id=f"menu_h_block_a_{this_week().isoformat()}",
                hostel_id="h_block_a",
                week_start=this_week(),
                status="published",
                photo_paths=[],
                ocr_note="rep-upload",
                created_by="u_rep_meera",
            )
        )

    run_db(c, _precreate_menu)
    result = c.portal.call(
        lambda: seed_database(c.app.state.sessionmaker, ensure_current_week=True)
    )
    assert result["skipped"] == 1 and result["menus"] == 0

    async def _menus(db):
        rows = (
            await db.execute(select(Menu).where(Menu.week_start == this_week()))
        ).scalars().all()
        return [(row.id, row.ocr_note) for row in rows]

    assert run_db(c, _menus) == [(f"menu_h_block_a_{this_week().isoformat()}", "rep-upload")]
