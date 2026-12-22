from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from rapidfuzz import fuzz
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import hostel_to_out, user_to_out
from app.core.config import Settings, get_settings
from app.core.deps import bearer_scheme, get_current_user, get_db, rate_limit
from app.core.errors import AppError
from app.core.security import create_dev_token, decode_access_token, identity_provider
from app.core.time import utcnow_naive
from app.db.base import new_id
from app.models.core import AuthIdentity, Dish, Hostel, User, UserDislike
from app.models.nudge import Nudge, Recommendation
from app.models.ops import Event, McpCall, OAuthState, PushSubscription, SwiggyLink
from app.models.order import Feedback, Order, OrderIntent
from app.schemas import (
    AuthConfigOut,
    BootstrapOut,
    DevLoginRequest,
    DishesOut,
    DishOut,
    DislikesOut,
    DislikesPut,
    HostelCreate,
    HostelOut,
    HostelsOut,
    MessageOut,
    MeUpdate,
    TokenResponse,
    UserOut,
)
from app.services.clerk_identity import verified_clerk_identity
from app.services.cohort import cohort_for_email
from app.services.colleges import get_college
from app.services.events import record_event
from app.services.hostels import create_hostel

router = APIRouter(prefix="/v1", tags=["auth & profile"])


def _dev_login_enabled(settings: Settings) -> bool:
    return bool(settings.is_dev_auth and settings.dev_auth_enabled)


def _is_academic_email(email: str) -> bool:
    domain = email.rsplit("@", 1)[-1].strip().lower()
    return domain.endswith((".ac.in", ".edu.in"))


async def _ensure_user(
    db: AsyncSession,
    settings: Settings,
    *,
    email: str,
    sub: str | None = None,
    display_name: str | None = None,
    provider: str | None = None,
) -> User:
    normalized = email.strip().lower()
    if not normalized or "@" not in normalized:
        raise AppError("UNAUTHENTICATED", "Your token has no usable email.", 401)

    if provider and settings.role_for_email(normalized) == "student" and not _is_academic_email(normalized):
        raise AppError(
            "FORBIDDEN",
            "Use a verified student email ending in .ac.in or .edu.in.",
            403,
        )

    identity: AuthIdentity | None = None
    if provider and sub:
        identity = (
            await db.execute(
                select(AuthIdentity).where(
                    AuthIdentity.provider == provider,
                    AuthIdentity.subject == sub,
                )
            )
        ).scalar_one_or_none()
    user = await db.get(User, identity.user_id) if identity is not None else None
    if user is not None and user.email != normalized:
        email_owner = (
            await db.execute(select(User).where(User.email == normalized))
        ).scalar_one_or_none()
        if email_owner is not None and email_owner.id != user.id:
            raise AppError("CONFLICT", "This email is already linked to another account.", 409)
        user.email = normalized
    if user is None:
        user = (await db.execute(select(User).where(User.email == normalized))).scalar_one_or_none()
    if user is None and sub:
        user = await db.get(User, sub)
        if user is not None and user.email != normalized:
            user = None
    if user is None:
        fallback_name = normalized.split("@")[0].replace(".", " ").replace("_", " ").title()
        subject_user = await db.get(User, sub) if sub and len(sub) <= 64 else None
        user = User(
            id=sub if sub and len(sub) <= 64 and subject_user is None else new_id(),
            email=normalized,
            display_name=(display_name or "").strip()[:120] or fallback_name,
            role=settings.role_for_email(normalized),
            pilot_cohort=cohort_for_email(normalized),
            diet="any",
            max_price=120,
            avoid_repeats=True,
            notify_opt_in=False,
        )
        db.add(user)
        await db.flush()
    else:
        preferred_role = settings.role_for_email(normalized)
        if preferred_role == "admin" and user.role != "admin":
            user.role = "admin"
        elif preferred_role == "rep" and user.role == "student":
            user.role = "rep"
        if not user.display_name and display_name:
            user.display_name = display_name.strip()[:120]

    if provider and sub and identity is None:
        db.add(AuthIdentity(provider=provider, subject=sub, user_id=user.id))
    return user


async def _dislike_count(db: AsyncSession, user_id: str) -> int:
    return int(
        (
            await db.execute(select(func.count()).select_from(UserDislike).where(UserDislike.user_id == user_id))
        ).scalar_one()
    )


async def _next_step(db: AsyncSession, user: User) -> str:
    if not user.college_id:
        return "college"
    if not user.hostel_id:
        return "hostel"
    if await _dislike_count(db, user.id) < 3:
        return "dislikes"
    if user.onboarded_at is None:
        return "budget"
    return "home"


@router.get("/auth/config", response_model=AuthConfigOut)
async def auth_config(settings: Settings = Depends(get_settings)) -> AuthConfigOut:
    return AuthConfigOut(
        auth_mode=settings.auth_mode,
        dev_login_enabled=_dev_login_enabled(settings),
    )


@router.post("/auth/dev-login", response_model=TokenResponse)
async def dev_login(
    payload: DevLoginRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: None = Depends(rate_limit("auth_dev_login", 10, 60)),
) -> TokenResponse:
    if not _dev_login_enabled(settings):
        raise AppError("FORBIDDEN", "Dev login is disabled. Sign in with Google.", 403)
    user = await _ensure_user(
        db, settings, email=payload.email, display_name=payload.display_name or None
    )
    await db.commit()
    token = create_dev_token(settings, user_id=user.id, email=user.email)
    return TokenResponse(access_token=token, user=await user_to_out(db, user))


@router.post("/auth/bootstrap", response_model=BootstrapOut)
async def bootstrap(
    credentials=Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BootstrapOut:
    if credentials is None or not credentials.credentials:
        raise AppError("UNAUTHENTICATED", "Sign in to continue.", 401)
    payload = await decode_access_token(settings, credentials.credentials)
    sub = str(payload.get("sub") or "") or None
    provider = identity_provider(settings, payload)
    if provider == "clerk":
        if not sub:
            raise AppError("UNAUTHENTICATED", "Your Clerk session has no account identifier.", 401)
        email, display_name = await verified_clerk_identity(settings, sub)
    else:
        email = str(payload.get("email") or "").strip().lower()
        metadata = payload.get("user_metadata") if isinstance(payload.get("user_metadata"), dict) else {}
        display_name = str(metadata.get("full_name") or metadata.get("name") or "") or None
    user = await _ensure_user(
        db,
        settings,
        email=email,
        sub=sub,
        display_name=display_name,
        provider=provider,
    )
    await db.commit()
    out = await user_to_out(db, user)
    return BootstrapOut(user=out, onboarded=out.onboarded, next_step=await _next_step(db, user))


@router.get("/me", response_model=UserOut)
async def get_me(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> UserOut:
    return await user_to_out(db, user)


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: MeUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    if payload.display_name is not None:
        name = payload.display_name.strip()
        if not name:
            raise AppError("VALIDATION_ERROR", "Name can't be empty.", 422)
        user.display_name = name[:120]
    if payload.college_id is not None:
        college = get_college(payload.college_id)
        if college is None:
            raise AppError("VALIDATION_ERROR", "Choose a college from the directory.", 422)
        if user.college_id != payload.college_id:
            user.college_id = payload.college_id
            user.hostel_id = None
    if payload.hostel_id is not None:
        hostel = await db.get(Hostel, payload.hostel_id)
        if hostel is None:
            raise AppError("VALIDATION_ERROR", "Pick a valid hostel.", 422)
        if not user.college_id:
            raise AppError("VALIDATION_ERROR", "Choose your college before choosing a hostel.", 422)
        if hostel.college_id != user.college_id:
            raise AppError("VALIDATION_ERROR", "Pick a hostel that belongs to your selected college.", 422)
        user.hostel_id = hostel.id
    if payload.diet is not None:
        user.diet = payload.diet
    if payload.max_price is not None:
        user.max_price = int(payload.max_price)
    if payload.avoid_repeats is not None:
        user.avoid_repeats = payload.avoid_repeats
    if payload.notify_opt_in is not None:
        user.notify_opt_in = payload.notify_opt_in

    if payload.complete_onboarding:
        if not user.college_id:
            raise AppError("VALIDATION_ERROR", "Pick your college first.", 422)
        if not user.hostel_id:
            raise AppError("VALIDATION_ERROR", "Pick your hostel first.", 422)
        hostel = await db.get(Hostel, user.hostel_id)
        if hostel is None or hostel.college_id != user.college_id:
            raise AppError("VALIDATION_ERROR", "Pick a hostel that belongs to your selected college.", 422)
        if await _dislike_count(db, user.id) < 3:
            raise AppError("VALIDATION_ERROR", "Pick at least 3 dishes you'd rather skip.", 422)
        if user.onboarded_at is None:
            user.onboarded_at = utcnow_naive()
            record_event(
                db,
                "onboarding_complete",
                user_id=user.id,
                props={"college_id": user.college_id, "hostel_id": user.hostel_id},
            )

    await db.commit()
    return await user_to_out(db, user)


@router.delete("/me", response_model=MessageOut)
async def delete_me(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> MessageOut:
    nudge_ids = select(Nudge.id).where(Nudge.user_id == user.id)
    await db.execute(delete(Order).where(Order.user_id == user.id))
    await db.execute(delete(OrderIntent).where(OrderIntent.user_id == user.id))
    await db.execute(delete(Feedback).where(Feedback.user_id == user.id))
    await db.execute(delete(Recommendation).where(Recommendation.nudge_id.in_(nudge_ids)))
    await db.execute(delete(Nudge).where(Nudge.user_id == user.id))
    await db.execute(delete(PushSubscription).where(PushSubscription.user_id == user.id))
    await db.execute(delete(SwiggyLink).where(SwiggyLink.user_id == user.id))
    await db.execute(delete(OAuthState).where(OAuthState.user_id == user.id))
    await db.execute(delete(UserDislike).where(UserDislike.user_id == user.id))
    await db.execute(delete(McpCall).where(McpCall.user_id == user.id))
    await db.execute(delete(Event).where(Event.user_id == user.id))
    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()
    return MessageOut(ok=True, message="Your account and taste profile were deleted.")


@router.get("/hostels", response_model=HostelsOut)
async def list_hostels(
    db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
) -> HostelsOut:
    if not user.college_id:
        return HostelsOut(items=[])
    query = select(Hostel).where(Hostel.college_id == user.college_id)
    hostels = (await db.execute(query.order_by(Hostel.campus.asc(), Hostel.name.asc()))).scalars().all()
    return HostelsOut(items=[hostel_to_out(h) for h in hostels])


@router.post("/hostels", response_model=HostelOut, status_code=201)
async def add_hostel(
    payload: HostelCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    _: None = Depends(rate_limit("hostel_create", 10, 60)),
) -> HostelOut:
    hostel = await create_hostel(db, user, payload.name)
    await db.commit()
    return hostel_to_out(hostel)


@router.get("/dishes", response_model=DishesOut)
async def list_dishes(
    q: str | None = Query(default=None, max_length=80),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DishesOut:
    dishes = (await db.execute(select(Dish))).scalars().all()
    query = (q or "").strip().lower()
    scored: list[tuple[int, float, Dish]] = []
    for dish in dishes:
        if not query:
            scored.append((0, 0.0, dish))
            continue
        haystacks = [dish.canonical_name, *(dish.aliases or [])]
        score = 0.0
        for hay in haystacks:
            lowered = str(hay).lower()
            if query in lowered or lowered in query:
                score = max(score, 100.0)
            else:
                score = max(score, float(fuzz.token_set_ratio(query, lowered)))
        if score >= 55:
            scored.append((1, score, dish))
    if query:
        scored.sort(key=lambda row: (-row[1], not row[2].is_default_trigger, row[2].canonical_name))
    else:
        scored.sort(key=lambda row: (not row[2].is_default_trigger, row[2].canonical_name))
    items = [
        DishOut(
            id=d.id,
            canonical_name=d.canonical_name,
            category=d.category,
            aliases=list(d.aliases or []),
            is_default_trigger=bool(d.is_default_trigger),
        )
        for _, _, d in scored
    ]
    return DishesOut(items=items)


async def _dislikes_out(db: AsyncSession, user_id: str) -> DislikesOut:
    rows = (
        await db.execute(
            select(Dish)
            .join(UserDislike, UserDislike.dish_id == Dish.id)
            .where(UserDislike.user_id == user_id)
            .order_by(Dish.canonical_name.asc())
        )
    ).scalars().all()
    items = [
        DishOut(
            id=d.id,
            canonical_name=d.canonical_name,
            category=d.category,
            aliases=list(d.aliases or []),
            is_default_trigger=bool(d.is_default_trigger),
        )
        for d in rows
    ]
    return DislikesOut(items=items, count=len(items))


@router.get("/me/dislikes", response_model=DislikesOut)
async def get_dislikes(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> DislikesOut:
    return await _dislikes_out(db, user.id)


@router.put("/me/dislikes", response_model=DislikesOut)
async def put_dislikes(
    payload: DislikesPut,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DislikesOut:
    unique_ids = list(dict.fromkeys(payload.dish_ids))
    if len(unique_ids) < 3:
        raise AppError("VALIDATION_ERROR", "Pick at least 3 dishes you'd rather skip.", 422)
    if len(unique_ids) > 60:
        raise AppError("VALIDATION_ERROR", "That's too many dishes — keep it under 60.", 422)
    found = (await db.execute(select(Dish.id).where(Dish.id.in_(unique_ids)))).scalars().all()
    if len(found) != len(unique_ids):
        raise AppError("VALIDATION_ERROR", "One of those dishes doesn't exist.", 422)

    existing = {
        row.dish_id: row
        for row in (
            await db.execute(select(UserDislike).where(UserDislike.user_id == user.id))
        ).scalars().all()
    }
    wanted = set(unique_ids)
    for dish_id, row in existing.items():
        if dish_id not in wanted:
            await db.delete(row)
    source = "profile" if user.onboarded_at is not None else "onboarding"
    for dish_id in unique_ids:
        if dish_id not in existing:
            db.add(UserDislike(user_id=user.id, dish_id=dish_id, weight=1.0, source=source))
    record_event(
        db,
        "dislikes_updated",
        user_id=user.id,
        props={"count": len(unique_ids), "source": source},
    )
    await db.commit()
    return await _dislikes_out(db, user.id)
