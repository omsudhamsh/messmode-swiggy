from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from app.core.config import Settings


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "production",
        "auth_mode": "clerk",
        "demo_mode": False,
        "token_encryption_key": Fernet.generate_key().decode(),
        "internal_cron_secret": "a-long-random-production-cron-secret",
        "cors_origins": "https://messmode.vercel.app",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_local_defaults_remain_usable() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_env == "local"
    assert settings.is_dev_auth is True


def test_production_accepts_hardened_settings() -> None:
    settings = _production_settings()
    assert settings.app_env == "production"
    assert settings.is_dev_auth is False


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"auth_mode": "dev"}, "AUTH_MODE=dev"),
        ({"demo_mode": True}, "DEMO_MODE"),
        ({"token_encryption_key": ""}, "TOKEN_ENCRYPTION_KEY is required"),
        ({"token_encryption_key": "not-a-fernet-key"}, "valid Fernet key"),
        ({"internal_cron_secret": "dev-cron-secret"}, "INTERNAL_CRON_SECRET"),
        ({"cors_origins": " , "}, "CORS_ORIGINS"),
    ],
)
def test_production_rejects_unsafe_configuration(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _production_settings(**overrides)
