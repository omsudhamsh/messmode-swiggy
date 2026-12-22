from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow_naive
from app.db.base import Base, new_id


class Nudge(Base):
    __tablename__ = "nudges"
    __table_args__ = (
        UniqueConstraint("user_id", "service_date", "meal_slot", name="uq_nudges_user_date_slot"),
        Index("ix_nudges_status_date", "status", "service_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    menu_id: Mapped[str | None] = mapped_column(
        ForeignKey("menus.id", ondelete="CASCADE"), nullable=True
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    meal_slot: Mapped[str] = mapped_column(String(12), nullable=False, default="dinner")
    trigger_type: Mapped[str] = mapped_column(String(16), nullable=False, default="dislike")
    trigger_dish_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="draft")  # draft | sent | cancelled
    channel: Mapped[str] = mapped_column(String(12), nullable=False, default="inapp")  # inapp | push | email
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    body: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    # Latest recommendation batch (also caches the no-recommendations note for a few hours).
    recs_batch: Mapped[str | None] = mapped_column(String(36), nullable=True)
    recs_provider: Mapped[str | None] = mapped_column(String(12), nullable=True)
    recs_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    recs_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    opened_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)


class Recommendation(Base):
    __tablename__ = "recommendations"
    __table_args__ = (Index("ix_recommendations_nudge", "nudge_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    nudge_id: Mapped[str] = mapped_column(ForeignKey("nudges.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(12), nullable=False, default="mock")  # mock | swiggy
    restaurant_id: Mapped[str] = mapped_column(String(120), nullable=False)
    restaurant_name: Mapped[str] = mapped_column(String(160), nullable=False)
    item_id: Mapped[str] = mapped_column(String(160), nullable=False)
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    eta_min: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rank_label: Mapped[str] = mapped_column(String(16), nullable=False)  # cheapest | fastest | best_value
    arrives_by: Mapped[str | None] = mapped_column(String(5), nullable=True)
    deep_link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
