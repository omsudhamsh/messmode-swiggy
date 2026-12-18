from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow_naive
from app.db.base import Base, new_id


class Hostel(Base):
    __tablename__ = "hostels"
    __table_args__ = (UniqueConstraint("campus", "name", name="uq_hostels_campus_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    college_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    campus: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    mess_close_time: Mapped[str] = mapped_column(String(5), nullable=False, default="19:30")
    timezone: Mapped[str] = mapped_column(String(40), nullable=False, default="Asia/Kolkata")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_hostel_id", "hostel_id"),
        Index("ix_users_role", "role"),
        Index("ix_users_pilot_cohort", "pilot_cohort"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    college_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    hostel_id: Mapped[str | None] = mapped_column(ForeignKey("hostels.id", ondelete="SET NULL"), nullable=True)
    diet: Mapped[str] = mapped_column(String(10), nullable=False, default="any")  # any | veg | nonveg
    max_price: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    avoid_repeats: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="student")  # student | rep | admin
    pilot_cohort: Mapped[str] = mapped_column(String(16), nullable=False, default="treated")  # treated | holdout
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive, nullable=False)


class AuthIdentity(Base):
    __tablename__ = "auth_identities"
    __table_args__ = (
        UniqueConstraint("provider", "subject", name="uq_auth_identities_provider_subject"),
        Index("ix_auth_identities_user_id", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    provider: Mapped[str] = mapped_column(String(16), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_id)
    canonical_name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    aliases: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_default_trigger: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Everyday staples (rice, curd, chapati) never trigger the repetition rule.
    is_staple: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)


class UserDislike(Base):
    __tablename__ = "user_dislikes"
    __table_args__ = (Index("ix_user_dislikes_user", "user_id"),)

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True
    )
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="onboarding")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, nullable=False)
