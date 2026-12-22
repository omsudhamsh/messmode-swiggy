from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class ErrorOut(BaseModel):
    code: str
    message: str
    retryable: bool = False


class ErrorEnvelope(BaseModel):
    error: ErrorOut


# ---------------------------------------------------------------------------
# Auth / profile
# ---------------------------------------------------------------------------

class AuthConfigOut(BaseModel):
    auth_mode: str
    dev_login_enabled: bool


class DevLoginRequest(BaseModel):
    email: str
    display_name: str | None = None

    @field_validator("email")
    @classmethod
    def valid_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1] or " " in v:
            raise ValueError("Enter a valid email address")
        return v


class HostelOut(ORMModel):
    id: str
    campus: str
    name: str
    mess_close_time: str


class HostelCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)

    @field_validator("name")
    @classmethod
    def normalized_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("Enter your hostel name.")
        return normalized


class CollegeOut(BaseModel):
    id: str
    name: str
    district: str
    state: str
    institution_type: str


class CollegesOut(BaseModel):
    items: list[CollegeOut]


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    college_id: str | None = None
    college_name: str | None = None
    hostel_id: str | None = None
    hostel_name: str | None = None
    diet: str
    max_price: int
    avoid_repeats: bool
    notify_opt_in: bool
    role: str
    pilot_cohort: str
    onboarded: bool
    onboarded_at: datetime | None = None
    created_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class BootstrapOut(BaseModel):
    user: UserOut
    onboarded: bool
    next_step: Literal["college", "hostel", "dislikes", "budget", "home"]


class MeUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    college_id: str | None = Field(default=None, max_length=80)
    hostel_id: str | None = None
    diet: Literal["any", "veg", "nonveg"] | None = None
    max_price: int | None = Field(default=None, ge=50, le=500)
    avoid_repeats: bool | None = None
    notify_opt_in: bool | None = None
    complete_onboarding: bool = False


class DishOut(ORMModel):
    id: str
    canonical_name: str
    category: str | None = None
    aliases: list[str] = Field(default_factory=list)
    is_default_trigger: bool = False


class DislikesOut(BaseModel):
    items: list[DishOut]
    count: int


class DislikesPut(BaseModel):
    dish_ids: list[str]


# ---------------------------------------------------------------------------
# Menus
# ---------------------------------------------------------------------------

class MenuItemOut(BaseModel):
    id: str
    service_date: date
    meal_slot: str
    dish_id: str | None = None
    dish_name: str | None = None
    raw_text: str
    confidence: float | None = None
    position: int = 0
    disliked: bool = False


class MenuDayOut(BaseModel):
    date: date
    weekday: str
    lunch: list[MenuItemOut]
    dinner: list[MenuItemOut]


class MenuWeekOut(BaseModel):
    menu_id: str
    hostel_id: str
    week_start: date
    status: str
    published_at: datetime | None = None
    days: list[MenuDayOut]


# ---------------------------------------------------------------------------
# Tonight
# ---------------------------------------------------------------------------

class TriggerDishOut(BaseModel):
    id: str
    name: str


class TriggerOut(BaseModel):
    type: str
    dishes: list[TriggerDishOut]
    reason: str


class RecommendationOut(BaseModel):
    id: str
    rank: str
    provider: str
    restaurant_id: str
    restaurant_name: str
    item_id: str
    item: str
    price: int
    estimated_total: int | None = None
    eta_min: int
    rating: float | None = None
    arrives_by: str | None = None
    deep_link: str | None = None


class TonightOut(BaseModel):
    date: date
    meal_slot: str = "dinner"
    service_status: Literal["upcoming", "closing", "closed"]
    mess_close_at: str
    minutes_to_close: int
    menu_published: bool
    verdict: Literal["skip", "safe", "no_menu"]
    trigger: TriggerOut | None = None
    recommendations: list[RecommendationOut] = Field(default_factory=list)
    recommendations_note: str | None = None
    feedback_prompt: bool = False
    nudge_id: str | None = None
    provider_mode: str = "mock"
    generated_at: datetime


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

class PrepareOrderRequest(BaseModel):
    recommendation_id: str


class CartItemOut(BaseModel):
    name: str
    qty: int
    price: int


class CartOut(BaseModel):
    provider: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemOut]
    item_total: int
    delivery_fee: int | None = None
    taxes: int | None = None
    to_pay: int
    eta_min: int
    address_label: str
    deep_link: str | None = None


class OrderIntentOut(BaseModel):
    intent_id: str
    cart: CartOut
    expires_at: datetime


class ConfirmOrderRequest(BaseModel):
    intent_id: str
    payment_method: Literal["cash"] = "cash"


class OrderOut(BaseModel):
    id: str
    status: str
    provider: str
    provider_order_id: str | None = None
    total: int
    payment_method: str
    placed_at: datetime | None = None
    restaurant_name: str | None = None
    item_name: str | None = None
    eta_text: str | None = None


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class FeedbackRequest(BaseModel):
    nudge_id: str | None = None
    response: Literal["ate_mess", "skipped", "ordered", "other"]
    reason: str | None = Field(default=None, max_length=255)


class FeedbackOut(BaseModel):
    feedback_id: str
    nudge_id: str | None = None
    response: str
    weights_updated: int = 0
    message: str


class FeedbackHistoryItem(BaseModel):
    id: str
    nudge_id: str | None = None
    service_date: date | None = None
    meal_slot: str | None = None
    trigger_type: str | None = None
    response: str
    reason: str | None = None
    created_at: datetime


class FeedbackHistoryOut(BaseModel):
    items: list[FeedbackHistoryItem]


# ---------------------------------------------------------------------------
# Notifications / push
# ---------------------------------------------------------------------------

class NotificationOut(BaseModel):
    id: str
    title: str
    body: str
    service_date: date
    meal_slot: str
    trigger_type: str
    channel: str
    status: str
    sent_at: datetime | None = None
    opened_at: datetime | None = None
    read: bool = False


class PushKeys(BaseModel):
    p256dh: str = Field(min_length=1)
    auth: str = Field(min_length=1)


class PushSubscribeRequest(BaseModel):
    endpoint: str = Field(min_length=10)
    keys: PushKeys
    user_agent: str | None = Field(default=None, max_length=300)


class PushEndpointRequest(BaseModel):
    endpoint: str = Field(min_length=10)


class PushSubscribeOut(BaseModel):
    subscribed: bool


# ---------------------------------------------------------------------------
# Rep menu ingestion
# ---------------------------------------------------------------------------

class RepItemOut(BaseModel):
    id: str | None = None
    service_date: date
    meal_slot: str
    raw_text: str
    dish_id: str | None = None
    dish_name: str | None = None
    confidence: float | None = None
    position: int = 0


class RepMenuOut(BaseModel):
    id: str
    hostel_id: str
    week_start: date
    status: str
    photo_paths: list[str] = Field(default_factory=list)
    ocr_note: str | None = None
    ocr_available: bool = False
    published_at: datetime | None = None
    items: list[RepItemOut] = Field(default_factory=list)


class RepItemIn(BaseModel):
    service_date: date
    meal_slot: Literal["lunch", "dinner"]
    raw_text: str = Field(min_length=1, max_length=200)
    dish_id: str | None = None


class RepDraftPut(BaseModel):
    items: list[RepItemIn]


class RepPublishOut(BaseModel):
    id: str
    status: str
    published_at: datetime


# ---------------------------------------------------------------------------
# Internal jobs / admin / integrations
# ---------------------------------------------------------------------------

class NudgeJobOut(BaseModel):
    job_run_id: str
    job: str
    status: str
    date: date
    slot: str
    stats: dict[str, Any]


class JobRunOut(ORMModel):
    id: str
    job: str
    started_at: datetime
    finished_at: datetime | None = None
    status: str
    stats: dict[str, Any]


class FunnelStage(BaseModel):
    key: str
    label: str
    count: int
    conversion_from_previous: float | None = None


class FunnelOut(BaseModel):
    days: int
    stages: list[FunnelStage]
    totals: dict[str, int]


class McpCallOut(ORMModel):
    id: str
    tool: str
    status: str
    latency_ms: int
    error_code: str | None = None
    user_id: str | None = None
    created_at: datetime


class SwiggyStatusOut(BaseModel):
    linked: bool
    status: str | None = None
    expires_at: datetime | None = None
    oauth_configured: bool = False


class SwiggyStartOut(BaseModel):
    authorize_url: str


class MessageOut(BaseModel):
    ok: bool
    message: str


class HealthOut(BaseModel):
    status: str = "ok"
    provider: str
    build_sha: str = "dev"
    env: str = "local"
    time: datetime


class HostelsOut(BaseModel):
    items: list[HostelOut]


class DishesOut(BaseModel):
    items: list[DishOut]


class OrdersOut(BaseModel):
    items: list[OrderOut]


class NotificationsOut(BaseModel):
    items: list[NotificationOut]
    unread_count: int


class RepMenuSummaryOut(BaseModel):
    id: str
    hostel_id: str
    week_start: date
    status: str
    ocr_note: str | None = None
    photo_count: int = 0
    item_count: int = 0
    published_at: datetime | None = None


class RepMenusOut(BaseModel):
    items: list[RepMenuSummaryOut]


class JobRunsOut(BaseModel):
    items: list[JobRunOut]


class McpCallsOut(BaseModel):
    items: list[McpCallOut]


class SeedSummaryOut(BaseModel):
    counts: dict[str, int]
    week_start: date
