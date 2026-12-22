from __future__ import annotations

from datetime import datetime
from functools import lru_cache

from cryptography.fernet import Fernet
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every value can be overridden by env var or backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Mess Mode API"
    app_env: str = "local"  # local | test | production
    api_base_url: str = "http://localhost:8000"
    web_base_url: str = "http://localhost:5173"
    dinner_service_time: str = "19:00"

    # Database. Default is a local SQLite file; production points at Supabase Postgres.
    database_url: str = "sqlite+aiosqlite:///./messmode.db"
    auto_create_tables: bool = True

    # Auth: dev, supabase, clerk, or dual (Clerk + existing Supabase sessions).
    auth_mode: str = "dev"
    dev_jwt_secret: str = "dev-only-messmode-secret-change-me"
    dev_jwt_ttl_minutes: int = 60 * 24 * 14
    dev_auth_enabled: bool = True
    supabase_url: str = ""
    supabase_jwks_url: str = ""
    supabase_jwt_secret: str = ""
    supabase_jwt_aud: str = "authenticated"
    clerk_issuer_url: str = ""
    clerk_jwks_url: str = ""
    clerk_secret_key: str = ""
    admin_emails: str = "admin@cmrcet.demo"
    rep_emails: str = "rep@cmrcet.demo,rep@cmrcet.in"
    demo_mode: bool = True
    rate_limit_enabled: bool = True
    app_build_sha: str = "dev"

    @field_validator("dinner_service_time")
    @classmethod
    def valid_dinner_service_time(cls, value: str) -> str:
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError("Dinner service time must use HH:MM (24-hour) format.") from exc
        return value

    @model_validator(mode="after")
    def validate_production_safety(self) -> Settings:
        """Fail fast instead of booting a production deployment with demo defaults."""
        if self.app_env.strip().lower() != "production":
            return self
        if self.is_dev_auth:
            raise ValueError("AUTH_MODE=dev is not allowed when APP_ENV=production.")
        if self.demo_mode:
            raise ValueError("DEMO_MODE must be false when APP_ENV=production.")
        if not self.token_encryption_key.strip():
            raise ValueError("TOKEN_ENCRYPTION_KEY is required when APP_ENV=production.")
        try:
            Fernet(self.token_encryption_key.encode("utf-8"))
        except Exception as exc:
            raise ValueError("TOKEN_ENCRYPTION_KEY must be a valid Fernet key.") from exc
        if not self.internal_cron_secret.strip() or self.internal_cron_secret == "dev-cron-secret":
            raise ValueError("Set a unique INTERNAL_CRON_SECRET when APP_ENV=production.")
        if not self.cors_origin_list:
            raise ValueError("CORS_ORIGINS must list your frontend origins when APP_ENV=production.")
        return self

    # Food provider: auto (linked users → live Swiggy, others → seeded catalogue), mock, or swiggy.
    food_provider: str = "auto"

    @field_validator("food_provider")
    @classmethod
    def valid_food_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"auto", "mock", "swiggy"}:
            raise ValueError("FOOD_PROVIDER must be auto, mock, or swiggy.")
        return normalized

    # Swiggy MCP / OAuth 2.1 + PKCE.
    swiggy_mcp_url: str = "https://mcp.swiggy.com/food"
    swiggy_oauth_base: str = "https://mcp.swiggy.com"
    swiggy_redirect_uri: str = "http://localhost:8000/v1/integrations/swiggy/callback"
    swiggy_client_id: str = ""
    swiggy_scope: str = "mcp:tools"

    # Storage: local folder for dev; Supabase Storage for deployed mode.
    storage_backend: str = "local"
    storage_dir: str = "./data/uploads"
    supabase_service_role_key: str = ""
    supabase_anon_key: str = ""
    supabase_storage_bucket: str = "menus"

    # Menu OCR. Without a key the rep review screen is manual entry.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Notifications.
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:builders@messmode.local"
    resend_api_key: str = ""
    email_from: str = "Mess Mode <onboarding@resend.dev>"

    # Secrets.
    token_encryption_key: str = ""
    internal_cron_secret: str = "dev-cron-secret"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def rep_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.rep_emails.split(",") if e.strip()}

    def role_for_email(self, email: str) -> str:
        normalized = email.strip().lower()
        if normalized in self.admin_email_set:
            return "admin"
        if normalized in self.rep_email_set:
            return "rep"
        return "student"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_dev_auth(self) -> bool:
        return self.auth_mode.lower() == "dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()
