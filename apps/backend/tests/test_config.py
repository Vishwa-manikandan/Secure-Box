from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_scan_roots_accept_comma_separated_values() -> None:
    settings = Settings(environment="test", scan_roots="a,b", _env_file=None)
    assert [path.name for path in settings.scan_roots] == ["a", "b"]


def test_wildcard_cors_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="test", cors_origins="*", _env_file=None)


def test_production_requires_secret_key() -> None:
    with pytest.raises(ValidationError, match="SECUREBOX_SECRET_KEY"):
        Settings(
            environment="production",
            database_url="postgresql+psycopg://user:pass@localhost/securebox",
            _env_file=None,
        )


def test_production_rejects_sqlite() -> None:
    with pytest.raises(ValidationError, match="PostgreSQL"):
        Settings(
            environment="production",
            secret_key="x" * 32,
            _env_file=None,
        )


def test_production_accepts_postgres_with_secret() -> None:
    settings = Settings(
        environment="production",
        secret_key="x" * 32,
        database_url="postgresql+psycopg://user:pass@localhost/securebox",
        app_origin="https://securebox.example",
        _env_file=None,
    )
    assert settings.is_production


def test_ai_enabled_requires_key_and_model() -> None:
    with pytest.raises(ValidationError, match="ai_api_key"):
        Settings(environment="test", ai_enabled=True, _env_file=None)


def test_ai_enabled_accepts_key_and_model() -> None:
    settings = Settings(
        environment="test",
        ai_enabled=True,
        ai_api_key="test-key",
        ai_model="test-model",
        _env_file=None,
    )
    assert settings.ai_enabled


def test_invalid_log_level_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="test", log_level="LOUD", _env_file=None)
