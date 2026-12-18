from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow_naive
from app.db.base import Base, new_id


class OrderIntent(Base):
    __tablename__ = "order_intents"
    __table_args__ = (Index("ix_order_intents_user", "user_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    recommendation_id: Mapped[str] = mapped_column(
        ForeignKey("recommendations.id", ondelete="RESTRICT"), nullable=False
    )
    cart_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    # open | placing | placed | failed | expired
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="open")
    provider: Mapped[str] = mapped_column(String(12), nullable=False, default="mock")
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("intent_id", name="uq_orders_intent"),
        Index("ix_orders_user_placed", "user_id", "placed_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    intent_id: Mapped[str | None] = mapped_column(ForeignKey("order_intents.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(12), nullable=False, default="mock")
    provider_order_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="placed")
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(12), nullable=False, default="cash")
    placed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    raw: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("user_id", "nudge_id", name="uq_feedback_user_nudge"),
        Index("ix_feedback_user", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    nudge_id: Mapped[str | None] = mapped_column(ForeignKey("nudges.id", ondelete="SET NULL"), nullable=True)
    response: Mapped[str] = mapped_column(String(16), nullable=False)  # ate_mess | skipped | ordered | other
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
