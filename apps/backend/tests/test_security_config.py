from __future__ import annotations

import json
import logging
import sys
from collections.abc import Callable

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError
from starlette.responses import Response

from app.core.config import Settings
from app.core.errors import CSRFInvalidError, InvalidTokenError
from app.core.logging import JsonFormatter
from app.core.security import (
    CSRF_HEADER,
    PASSWORD_ITERATIONS,
    PASSWORD_MAX_ITERATIONS,
    PASSWORD_MIN_ITERATIONS,
    apply_auth_cookies,
    cookie_specs,
    decrypt_github_token,
    encrypt_github_token,
    generate_csrf_token,
    hash_csrf_token,
    hash_password,
    validate_csrf,
    validate_password_strength,
    verify_password,
)


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "production",
        "secret_key": "x" * 32,
        "database_url": "postgresql+psycopg://user:pass@localhost/securebox",
        "app_origin": "https://securebox.example",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_password_hash_round_trip_never_contains_plaintext() -> None:
    password = "correct horse battery staple"
    encoded = hash_password(password)

    assert encoded.startswith(f"pbkdf2_sha256${PASSWORD_ITERATIONS}$")
    assert password not in encoded
    assert verify_password(password, encoded)
    assert not verify_password("wrong password", encoded)


def test_password_iteration_bounds_and_malformed_hashes_are_safe() -> None:
    assert not verify_password("password", "not-a-valid-hash")
    assert not verify_password("password", "pbkdf2_sha256$600000$bad$hash")
    with pytest.raises(ValueError):
        hash_password("password", iterations=PASSWORD_MIN_ITERATIONS - 1)
    with pytest.raises(ValueError):
        hash_password("password", iterations=PASSWORD_MAX_ITERATIONS + 1)


def test_password_strength_uses_the_configured_minimum(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(password_min_length=14)
    validate_password_strength("a" * 14, settings=settings)
    with pytest.raises(ValueError):
        validate_password_strength("a" * 13, settings=settings)


def test_csrf_tokens_are_hashed_and_origin_is_checked(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    raw_token = generate_csrf_token()
    cookie_hash = hash_csrf_token(raw_token)

    assert raw_token not in cookie_hash
    assert CSRF_HEADER == "X-CSRF-Token"
    # The browser echoes the readable cookie value; the raw token stays server-side.
    validate_csrf(
        cookie_hash,
        cookie_hash,
        settings.app_origin,
        settings,
        sec_fetch_site="same-origin",
    )
    with pytest.raises(CSRFInvalidError):
        validate_csrf(cookie_hash, "wrong-token", settings.app_origin, settings)
    with pytest.raises(CSRFInvalidError):
        validate_csrf(cookie_hash, cookie_hash, "https://evil.example", settings)
    with pytest.raises(CSRFInvalidError):
        validate_csrf(
            cookie_hash,
            cookie_hash,
            settings.app_origin,
            settings,
            sec_fetch_site="cross-site",
        )


def test_auth_cookies_have_exact_security_attributes(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    response = Response()
    apply_auth_cookies(
        response,
        settings,
        access_token="access-value",
        refresh_token="refresh-value",
        csrf_token="csrf-value",
    )
    headers = response.headers.getlist("set-cookie")

    access = next(header for header in headers if header.startswith("sb_access="))
    refresh = next(header for header in headers if header.startswith("sb_refresh="))
    csrf = next(header for header in headers if header.startswith("sb_csrf="))

    assert "Path=/" in access
    assert "Max-Age=900" in access
    assert "HttpOnly" in access
    assert "SameSite=lax" in access
    assert "Secure" not in access

    assert "Path=/api/v1/auth" in refresh
    assert "Max-Age=604800" in refresh
    assert "HttpOnly" in refresh
    assert "SameSite=strict" in refresh
    assert "Secure" not in refresh

    assert hash_csrf_token("csrf-value") in csrf
    assert "HttpOnly" not in csrf
    assert "SameSite=strict" in csrf
    assert "Path=/" in csrf


def test_production_cookies_are_secure() -> None:
    settings = _production_settings()
    specs = cookie_specs(
        settings,
        access_token="access",
        refresh_token="refresh",
        csrf_token="csrf",
    )
    assert settings.cookie_secure is True
    assert all(spec.secure for spec in specs)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"local_scan_enabled": True}, "local_scan_enabled"),
        ({"remediation_test_command": ["pytest"]}, "remediation_test_command"),
        ({"cookie_secure": False}, "cookie_secure"),
        ({"app_origin": "http://securebox.example"}, "HTTPS"),
        ({"github_api_base": "http://api.github.com"}, "HTTPS"),
        ({"access_token_ttl_seconds": 901}, "access_token_ttl_seconds"),
        ({"refresh_token_ttl_seconds": 604_801}, "refresh_token_ttl_seconds"),
        ({"csrf_token_ttl_seconds": 604_801}, "csrf_token_ttl_seconds"),
        ({"password_min_length": 11}, "password_min_length"),
    ],
)
def test_production_rejects_unsafe_settings(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        _production_settings(**overrides)


def test_production_rejects_an_invalid_github_fernet_key() -> None:
    with pytest.raises(ValidationError, match="valid Fernet key"):
        _production_settings(github_credentials_key="not-a-key")


def test_production_accepts_a_valid_github_fernet_key() -> None:
    key = Fernet.generate_key().decode("ascii")
    settings = _production_settings(
        github_enabled=True,
        github_credentials_key=key,
    )
    assert settings.github_enabled


def test_production_accepts_https_github_api_base() -> None:
    settings = _production_settings(github_api_base="https://github.example/api/v3")
    assert settings.github_api_base == "https://github.example/api/v3"


def test_non_production_allows_http_github_api_base() -> None:
    settings = Settings(
        environment="test",
        github_api_base="http://127.0.0.1:8080",
        _env_file=None,
    )
    assert settings.github_api_base == "http://127.0.0.1:8080"


def test_production_accepts_stricter_ttl_and_password_policy() -> None:
    settings = _production_settings(
        access_token_ttl_seconds=600,
        refresh_token_ttl_seconds=86_400,
        csrf_token_ttl_seconds=3_600,
        password_min_length=14,
    )
    assert settings.access_token_ttl_seconds == 600
    assert settings.refresh_token_ttl_seconds == 86_400
    assert settings.csrf_token_ttl_seconds == 3_600
    assert settings.password_min_length == 14


def test_local_configuration_defaults_to_non_secure_cookies() -> None:
    settings = Settings(environment="test", _env_file=None)
    assert settings.cookie_secure is False


def test_log_redaction_removes_secret_material() -> None:
    record = logging.LogRecord(
        name="securebox.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="request completed",
        args=(),
        exc_info=None,
    )
    record.context = {
        "password": "plain-password",
        "password_hash": "pbkdf2-hash-secret",
        "authorization": "Bearer access-secret",
        "cookie": "sb_access=cookie-secret",
        "refresh_token": "refresh-secret",
        "csrf": "csrf-secret",
        "github_token": "github-secret",
    }

    formatted = JsonFormatter().format(record)
    assert "plain-password" not in formatted
    assert "access-secret" not in formatted
    assert "pbkdf2-hash-secret" not in formatted
    assert "cookie-secret" not in formatted
    assert "refresh-secret" not in formatted
    assert "csrf-secret" not in formatted
    assert "github-secret" not in formatted
    assert "[REDACTED]" in formatted


def test_github_credentials_encrypt_and_decrypt(
    make_settings: Callable[..., Settings],
) -> None:
    key = Fernet.generate_key().decode("ascii")
    settings = make_settings(github_credentials_key=key)
    ciphertext = encrypt_github_token("ghp_test-token-value", settings)

    assert "ghp_test-token-value" not in ciphertext
    assert decrypt_github_token(ciphertext, settings) == "ghp_test-token-value"


def test_invalid_github_ciphertext_uses_the_stable_error(
    make_settings: Callable[..., Settings],
) -> None:
    key = Fernet.generate_key().decode("ascii")
    settings = make_settings(github_credentials_key=key)
    with pytest.raises(InvalidTokenError):
        decrypt_github_token("not-a-fernet-ciphertext", settings)


def test_log_redaction_also_covers_exception_text() -> None:
    try:
        raise RuntimeError("failed with ghp_" + "a" * 36)
    except RuntimeError:
        exc_info = sys.exc_info()

    record = logging.LogRecord(
        name="securebox.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="request failed",
        args=(),
        exc_info=exc_info,
    )
    formatted = JsonFormatter().format(record)
    assert "ghp_a" not in formatted
    assert "[REDACTED]" in formatted


def test_json_formatter_is_serializable() -> None:
    record = logging.LogRecord(
        name="securebox.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="safe message",
        args=(),
        exc_info=None,
    )
    assert json.loads(JsonFormatter().format(record))["message"] == "safe message"
