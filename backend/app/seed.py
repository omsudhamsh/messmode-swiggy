"""Deterministic demo seed: one campus hostel, 28 canonical dishes, a published trigger-heavy
week menu, 50 students (demo user + 49 cohort), a mess rep and a pilot admin.

Run with `python -m app.seed --reset` (or `POST /v1/dev/reset` in dev mode).
On an existing database, `python -m app.seed --ensure-current-week` adds only the
missing published menu for the current week and preserves accounts, links and orders.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.time import monday_of, today_ist, utcnow_naive
from app.db.session import init_models, make_engine, make_sessionmaker
from app.models.core import Dish, Hostel, User, UserDislike
from app.models.menu import Menu, MenuItem
from app.models.nudge import Nudge, Recommendation
from app.models.ops import Event, JobRun, McpCall, OAuthState, PushSubscription, SwiggyLink
from app.models.order import Feedback, Order, OrderIntent

CAMPUS = "CMR Group of Institutions, Kandlakoya (CMRCET demo)"
# CMR COLLEGE OF ENGINEERING & TECHNOLOGY (CMRCET), Kandlakoya — the team's campus.
COLLEGE_ID = "aicte:1-46228238957"
HOSTEL_ID = "h_block_a"
HOSTEL_NAME = "Block A"
MESS_CLOSE = "22:00"
DEMO_USER_ID = "u_demo_aarav"
DEMO_EMAIL = "aarav@cmrcet.demo"
REP_USER_ID = "u_rep_meera"
REP_EMAIL = "rep@cmrcet.demo"
ADMIN_USER_ID = "u_admin_pilot"
ADMIN_EMAIL = "admin@cmrcet.demo"
STUDENT_COUNT = 49  # + the demo user = 50 seeded students
HOLDOUT_EVERY = 7  # 7 holdouts among 49 classmates (~14%)

# (id, canonical_name, aliases, category, default_trigger)
DISHES: list[tuple[str, str, list[str], str, bool]] = [
    (
        "d_bitter_gourd_fry",
        "Bitter gourd fry",
        ["karela", "kakarakaya", "beerakaya fry", "bitter gourd"],
        "Veg curries",
        True,
    ),
    (
        "d_ridge_gourd_curry",
        "Ridge gourd curry",
        ["beerakaya", "turai", "dodka", "ridge gourd"],
        "Veg curries",
        True,
    ),
    (
        "d_gourd_pumpkin_curry",
        "Gourd & pumpkin curry",
        ["sorakaya", "kaddu", "lauki", "anapakaya", "gourd and pumpkin"],
        "Veg curries",
        True,
    ),
    ("d_mixed_veg_curry", "Mixed veg curry", ["mixed veg", "vegetable curry", "mix veg"], "Veg curries", True),
    ("d_plain_dal", "Plain dal", ["dal", "pappu", "sambar dal", "dal fry"], "Dals", True),
    ("d_egg_curry", "Egg curry", ["kodi guddu", "egg masala", "anda curry"], "Non-veg", True),
    ("d_sambar", "Sambar", ["sambhar", "sambaru"], "Dals", False),
    ("d_veg_pulao", "Veg pulao", ["pulao", "veg rice", "vegetable pulao"], "Rice", False),
    ("d_lemon_rice", "Lemon rice", ["chitranna", "nimmakaya rice", "nimmakaya annam"], "Rice", False),
    ("d_curd_rice", "Curd rice", ["daddojanam", "perugu annam", "thayir sadam"], "Rice", False),
    ("d_chapati", "Chapati", ["roti", "phulka", "chapathi"], "Breads", False),
    ("d_paneer_butter_masala", "Paneer butter masala", ["paneer", "pbm", "paneer masala"], "Veg curries", False),
    ("d_chicken_curry", "Chicken curry", ["chicken", "kodi kura", "chicken masala"], "Non-veg", False),
    ("d_fried_rice", "Fried rice", ["veg fried rice", "fr", "vegetable fried rice"], "Indo-Chinese", False),
    ("d_manchurian", "Manchurian", ["veg manchurian", "gobi manchurian"], "Indo-Chinese", False),
    ("d_paneer_kathi_roll", "Paneer kathi roll", ["kathi roll", "wrap", "paneer roll"], "Snacks", False),
    ("d_mini_thali", "Mini thali", ["thali", "meals", "mini meals"], "Thali", False),
    ("d_veg_biryani", "Veg biryani", ["biryani", "veg dum biryani", "vegetable biryani"], "Rice", False),
    ("d_idli", "Idli", ["idly", "steamed idli"], "Breakfast", False),
    ("d_dosa", "Dosa", ["masala dosa", "dosai"], "Breakfast", False),
    ("d_upma", "Upma", ["uppuma", "uppittu"], "Breakfast", False),
    ("d_poha", "Poha", ["avalakki", "pauwa"], "Breakfast", False),
    ("d_aloo_paratha", "Aloo paratha", ["paratha", "aloo parantha", "aloo parata"], "Breakfast", False),
    ("d_rajma", "Rajma", ["rajma curry", "rajma masala"], "Veg curries", False),
    ("d_chole", "Chole", ["chana masala", "chole bhature", "chana curry"], "Veg curries", False),
    ("d_rice", "Rice", ["steamed rice", "annam", "white rice"], "Rice", False),
    ("d_rasam", "Rasam", ["charu", "rasam"], "Dals", False),
    ("d_curd", "Curd", ["perugu", "dahi", "yogurt"], "Sides", False),
]

DEFAULT_TRIGGER_IDS = [d[0] for d in DISHES if d[4]]
# Everyday staples never trigger the repetition rule (only dishes like Fried rice do).
STAPLE_IDS = {"d_rice", "d_curd", "d_chapati"}

# Week starting Monday. Tuesday + Thursday dinners are the trigger nights; Fried rice repeats
# on Wednesday and Friday dinners to exercise the repetition rule.
MENU_PLAN: dict[int, dict[str, list[str]]] = {
    0: {
        "lunch": ["Rice", "Sambar", "Mixed veg curry", "Curd"],
        "dinner": ["Chapati", "Paneer butter masala", "Rice", "Curd"],
    },
    1: {
        "lunch": ["Veg pulao", "Egg curry", "Curd"],
        "dinner": ["Bitter gourd fry", "Ridge gourd curry", "Plain dal", "Rice", "Chapati"],
    },
    2: {
        "lunch": ["Chole", "Chapati", "Rice"],
        "dinner": ["Fried rice", "Manchurian", "Curd"],
    },
    3: {
        "lunch": ["Lemon rice", "Curd", "Poha"],
        "dinner": ["Gourd & pumpkin curry", "Mixed veg curry", "Sambar", "Rice"],
    },
    4: {
        "lunch": ["Rice", "Rajma", "Chapati"],
        "dinner": ["Fried rice", "Egg curry", "Curd"],
    },
    5: {
        "lunch": ["Veg biryani", "Curd"],
        "dinner": ["Chapati", "Chicken curry", "Rice"],
    },
    6: {
        "lunch": ["Mini thali", "Curd"],
        "dinner": ["Veg pulao", "Paneer butter masala", "Curd"],
    },
}

DEMO_DISLIKES = [
    "d_bitter_gourd_fry",
    "d_ridge_gourd_curry",
    "d_gourd_pumpkin_curry",
    "d_mixed_veg_curry",
    "d_plain_dal",
    "d_egg_curry",
]

FIRST_NAMES = [
    "Ananya", "Rohan", "Sneha", "Vikram", "Priya", "Arjun", "Kavya", "Nikhil", "Meghana", "Siddharth",
    "Ishita", "Karthik", "Divya", "Aditya", "Lakshmi", "Harsha", "Nandini", "Teja", "Pooja", "Varun",
    "Shreya", "Manoj", "Bhavana", "Rahul", "Keerthi", "Sai", "Tanvi", "Yashwanth", "Aparna", "Deepak",
]

WIPE_ORDER = [
    Order,
    OrderIntent,
    Feedback,
    Recommendation,
    Nudge,
    PushSubscription,
    SwiggyLink,
    OAuthState,
    McpCall,
    Event,
    JobRun,
    MenuItem,
    Menu,
    UserDislike,
    User,
    Dish,
    Hostel,
]


async def wipe_all(db: AsyncSession) -> None:
    for model in WIPE_ORDER:
        await db.execute(delete(model))
    await db.commit()


def _fill_dislikes(selected: list[str]) -> list[str]:
    ordered = list(dict.fromkeys(selected))
    for dish_id in DEFAULT_TRIGGER_IDS:
        if len(ordered) >= 3:
            break
        if dish_id not in ordered:
            ordered.append(dish_id)
    return ordered


def _student_dislikes(index: int) -> list[str]:
    # A few students skip only dishes that aren't on tonight's (Thursday) menu, so the nudge
    # job has real unmatched users alongside matched ones.
    if index in (11, 23, 37):
        return ["d_paneer_butter_masala", "d_chicken_curry", "d_veg_biryani"]
    selected: list[str] = []
    if index % 2 == 0:
        selected.append("d_bitter_gourd_fry")
    if index % 3 != 0:
        selected.append("d_ridge_gourd_curry")
    if index % 4 != 0:
        selected.append("d_gourd_pumpkin_curry")
    if index % 5 != 0:
        selected.append("d_mixed_veg_curry")
    if index % 2 == 1:
        selected.append("d_plain_dal")
    if index % 3 == 1 or index % 7 == 0:
        selected.append("d_egg_curry")
    return _fill_dislikes(selected)


async def _already_seeded(db: AsyncSession) -> bool:
    demo_user = await db.scalar(select(User.id).where(User.email == DEMO_EMAIL))
    return demo_user is not None and await db.get(Hostel, HOSTEL_ID) is not None


async def _ensure_week_menu(
    db: AsyncSession,
    week: date,
    *,
    created_by: str | None,
    now_utc: datetime,
) -> tuple[bool, int]:
    """Create the seeded published menu for `week` if it does not exist yet."""
    dish_by_name = {name: dish_id for dish_id, name, _, _, _ in DISHES}
    menu_id = f"menu_{HOSTEL_ID}_{week.isoformat()}"
    if await db.get(Menu, menu_id) is not None:
        return False, 0

    db.add(
        Menu(
            id=menu_id,
            hostel_id=HOSTEL_ID,
            week_start=week,
            status="published",
            photo_paths=[],
            ocr_note="seeded",
            created_by=created_by,
            published_at=now_utc - timedelta(hours=20),
        )
    )
    await db.flush()

    item_count = 0
    for day_index in range(7):
        service_date = week + timedelta(days=day_index)
        for slot in ("lunch", "dinner"):
            for position, dish_name in enumerate(MENU_PLAN[day_index][slot]):
                dish_id = dish_by_name[dish_name]
                db.add(
                    MenuItem(
                        id=f"mi_{week.strftime('%Y%m%d')}_{day_index}_{slot[0]}_{position}",
                        menu_id=menu_id,
                        service_date=service_date,
                        meal_slot=slot,
                        dish_id=dish_id,
                        raw_text=dish_name,
                        confidence=1.0,
                        position=position,
                    )
                )
                item_count += 1
    await db.flush()
    return True, item_count


def _merge_seed_user(existing: User | None, seeded: User) -> User:
    if existing is None:
        return seeded
    for field in (
        "display_name",
        "college_id",
        "hostel_id",
        "diet",
        "max_price",
        "avoid_repeats",
        "notify_opt_in",
        "role",
        "pilot_cohort",
        "onboarded_at",
    ):
        setattr(existing, field, getattr(seeded, field))
    return existing


async def seed_database(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    reset: bool = False,
    week_start: date | None = None,
    ensure_current_week: bool = False,
) -> dict[str, int]:
    async with session_factory() as db:
        if reset:
            await wipe_all(db)
        elif await _already_seeded(db):
            week = monday_of(week_start or today_ist())
            if ensure_current_week:
                now_utc = utcnow_naive()
                creator = (
                    await db.scalar(select(User.id).where(User.email == REP_EMAIL).limit(1))
                    or await db.scalar(select(User.id).where(User.email == DEMO_EMAIL).limit(1))
                )
                created, item_count = await _ensure_week_menu(
                    db, week, created_by=creator, now_utc=now_utc
                )
                await db.commit()
                return {
                    "skipped": 0 if created else 1,
                    "menus": 1 if created else 0,
                    "menu_items": item_count,
                    "week_start_ordinal": week.toordinal(),
                }
            return {"skipped": 1, "dish_count": len(DISHES), "student_count": STUDENT_COUNT + 1}

        week = monday_of(week_start or today_ist())
        now_utc = utcnow_naive()
        onboarded_at = now_utc - timedelta(days=3)

        # ---------------------------------------------------------------- campus
        hostel = await db.get(Hostel, HOSTEL_ID)
        if hostel is None:
            db.add(
                Hostel(
                    id=HOSTEL_ID,
                    college_id=COLLEGE_ID,
                    campus=CAMPUS,
                    name=HOSTEL_NAME,
                    mess_close_time=MESS_CLOSE,
                    timezone="Asia/Kolkata",
                )
            )
        else:
            hostel.college_id = COLLEGE_ID
            hostel.campus = CAMPUS
            hostel.name = HOSTEL_NAME
            hostel.mess_close_time = MESS_CLOSE
            hostel.timezone = "Asia/Kolkata"

        # ---------------------------------------------------------------- dishes
        for dish_id, name, aliases, category, is_trigger in DISHES:
            db.add(
                Dish(
                    id=dish_id,
                    canonical_name=name,
                    aliases=aliases,
                    category=category,
                    is_default_trigger=is_trigger,
                    is_staple=dish_id in STAPLE_IDS,
                )
            )
        await db.flush()

        # ---------------------------------------------------------------- people
        demo_seed = User(
            id=DEMO_USER_ID,
            email=DEMO_EMAIL,
            display_name="Aarav",
            college_id=COLLEGE_ID,
            hostel_id=HOSTEL_ID,
            diet="veg",
            max_price=120,
            avoid_repeats=True,
            notify_opt_in=True,
            role="student",
            pilot_cohort="treated",
            onboarded_at=onboarded_at,
        )
        rep_seed = User(
            id=REP_USER_ID,
            email=REP_EMAIL,
            display_name="Meera (Mess Rep)",
            college_id=COLLEGE_ID,
            hostel_id=HOSTEL_ID,
            diet="any",
            max_price=120,
            avoid_repeats=True,
            notify_opt_in=False,
            role="rep",
            pilot_cohort="treated",
            onboarded_at=onboarded_at,
        )
        admin_seed = User(
            id=ADMIN_USER_ID,
            email=ADMIN_EMAIL,
            display_name="Pilot Admin",
            college_id=COLLEGE_ID,
            hostel_id=HOSTEL_ID,
            diet="any",
            max_price=120,
            avoid_repeats=True,
            notify_opt_in=False,
            role="admin",
            pilot_cohort="treated",
            onboarded_at=onboarded_at,
        )
        student_emails = [f"student{i:02d}@cmrcet.demo" for i in range(1, STUDENT_COUNT + 1)]
        existing_users = (
            await db.execute(select(User).where(User.email.in_([DEMO_EMAIL, REP_EMAIL, ADMIN_EMAIL, *student_emails])))
        ).scalars().all()
        users_by_email = {user.email: user for user in existing_users}

        def persist_seed_user(seeded: User) -> User:
            user = _merge_seed_user(users_by_email.get(seeded.email), seeded)
            if seeded.email not in users_by_email:
                db.add(user)
                users_by_email[seeded.email] = user
            return user

        demo = persist_seed_user(demo_seed)
        rep = persist_seed_user(rep_seed)
        persist_seed_user(admin_seed)

        students: list[User] = []
        for i in range(1, STUDENT_COUNT + 1):
            students.append(
                persist_seed_user(
                    User(
                        id=f"u_student_{i:02d}",
                        email=f"student{i:02d}@cmrcet.demo",
                        display_name=f"{FIRST_NAMES[(i - 1) % len(FIRST_NAMES)]} {chr(65 + (i % 26))}.",
                        college_id=COLLEGE_ID,
                        hostel_id=HOSTEL_ID,
                        diet=["any", "veg", "nonveg"][i % 3],
                        max_price=[120, 100, 120, 110, 99, 130][i % 6],
                        avoid_repeats=(i % 4 != 0),
                        notify_opt_in=(i % 3 == 0),
                        role="student",
                        pilot_cohort="holdout" if i % HOLDOUT_EVERY == 0 else "treated",
                        onboarded_at=now_utc - timedelta(days=(i % 5) + 1),
                    )
                )
            )
        await db.flush()

        # ---------------------------------------------------------------- dislikes
        for dish_id in DEMO_DISLIKES:
            db.add(UserDislike(user_id=demo.id, dish_id=dish_id, weight=1.0, source="onboarding"))
        for i, student in enumerate(students, start=1):
            for dish_id in _student_dislikes(i):
                db.add(
                    UserDislike(
                        user_id=student.id,
                        dish_id=dish_id,
                        weight=1.0,
                        source="onboarding",
                    )
                )

        # ---------------------------------------------------------------- week menu
        _, item_count = await _ensure_week_menu(
            db, week, created_by=rep.id, now_utc=now_utc
        )

        await db.commit()

        # ---------------------------------------------------------------- summary
        user_total = int(
            (await db.execute(select(func.count()).select_from(User).where(User.role == "student"))).scalar_one()
        )
        dislike_total = int((await db.execute(select(func.count()).select_from(UserDislike))).scalar_one())
        return {
            "hostels": 1,
            "dishes": len(DISHES),
            "users": user_total + 2,
            "students": user_total,
            "dislikes": dislike_total,
            "menus": 1,
            "menu_items": item_count,
            "week_start_ordinal": week.toordinal(),
        }


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Mess Mode demo database")
    parser.add_argument("--reset", action="store_true", help="Wipe all data first")
    parser.add_argument(
        "--week-start",
        type=date.fromisoformat,
        default=None,
        help="Monday of the menu week (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--ensure-current-week",
        action="store_true",
        help="If already seeded, add the current week's published menu only when missing",
    )
    args = parser.parse_args()

    from app.core.config import get_settings

    settings = get_settings()
    engine = make_engine(settings)
    await init_models(engine)
    factory = make_sessionmaker(engine)
    counts = await seed_database(
        factory,
        reset=args.reset,
        week_start=args.week_start,
        ensure_current_week=args.ensure_current_week,
    )
    print("Seed complete:", counts)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
