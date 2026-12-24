"""Security primitives.

This module contains no HTTP routes; ``app.api.routes.auth`` composes it.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlparse

import jwt
from cryptography.fernet import Fernet
from cryptography.fernet import InvalidToken as FernetInvalidToken
from starlette.responses import Response

from app.core.config import Settings
from app.core.errors import CSRFInvalidError, InvalidTokenError

PASSWORD_SCHEME = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 600_000
PASSWORD_MIN_ITERATIONS = 600_000
PASSWORD_MAX_ITERATIONS = 2_000_000
PASSWORD_SALT_BYTES = 16
PASSWORD_DIGEST_BYTES = 32
MAX_PASSWORD_LENGTH = 4_096

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_VERSION = 1
REFRESH_TOKEN_BYTES = 48
CSRF_TOKEN_BYTES = 32
CSRF_HEADER = "X-CSRF-Token"

COOKIE_ACCESS = "sb_access"
COOKIE_REFRESH = "sb_refresh"
COOKIE_CSRF = "sb_csrf"

SameSite = Literal["lax", "strict", "none"]


def ensure_utc(value: datetime) -> datetime:
    """Normalize a database datetime to timezone-aware UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _encode_base64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode_base64(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _validate_password_iterations(iterations: int) -> None:
    if (
        isinstance(iterations, bool)
        or not isinstance(iterations, int)
        or not PASSWORD_MIN_ITERATIONS <= iterations <= PASSWORD_MAX_ITERATIONS
    ):
        raise ValueError(
            f"password iterations must be between {PASSWORD_MIN_ITERATIONS} "
            f"and {PASSWORD_MAX_ITERATIONS}"
        )


def validate_password_strength(password: str, *, settings: Settings) -> None:
    """Validate the configured minimum policy; hashing itself is format-driven."""
    min_length = settings.password_min_length
    if len(password) < min_length:
        raise ValueError(f"password must be at least {min_length} characters")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"password must be at most {MAX_PASSWORD_LENGTH} characters")


def hash_password(password: str, *, iterations: int = PASSWORD_ITERATIONS) -> str:
    """Hash a password with versioned PBKDF2-HMAC-SHA256 parameters."""
    _validate_password_iterations(iterations)
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"password must be at most {MAX_PASSWORD_LENGTH} characters")
    salt = secrets.token_bytes(PASSWORD_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{PASSWORD_SCHEME}${iterations}${_encode_base64(salt)}${_encode_base64(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    """Verify a password without raising on malformed stored hashes."""
    try:
        scheme, iteration_text, salt_text, digest_text = encoded.split("$")
        if scheme != PASSWORD_SCHEME:
            return False
        iterations = int(iteration_text)
        _validate_password_iterations(iterations)
        salt = _decode_base64(salt_text)
        expected = _decode_base64(digest_text)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    except (AttributeError, TypeError, ValueError):
        return False
    return hmac.compare_digest(candidate, expected)


def _jwt_secret(settings: Settings) -> str:
    if settings.secret_key is None:
        raise ValueError("SECUREBOX_SECRET_KEY is required for access tokens")
    return settings.secret_key.get_secret_value()


@dataclass(frozen=True)
class AccessTokenClaims:
    user_id: int
    session_id: str
    token_id: str
    issued_at: datetime
    expires_at: datetime


def create_access_token(
    user_id: int,
    session_id: str,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> str:
    issued_at = ensure_utc(now or datetime.now(UTC))
    expires_at = issued_at + timedelta(seconds=settings.access_token_ttl_seconds)
    payload = {
        "sub": str(user_id),
        "sid": session_id,
        "jti": secrets.token_urlsafe(16),
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "ver": ACCESS_TOKEN_VERSION,
    }
    return jwt.encode(payload, _jwt_secret(settings), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, settings: Settings) -> AccessTokenClaims:
    try:
        payload = jwt.decode(
            token,
            _jwt_secret(settings),
            algorithms=[JWT_ALGORITHM],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "sid", "jti", "iat", "exp", "iss", "aud", "ver"]},
        )
    except jwt.PyJWTError:
        raise InvalidTokenError("Invalid or expired access token.") from None

    try:
        version = payload["ver"]
        subject = payload["sub"]
        session_id = payload["sid"]
        token_id = payload["jti"]
        issued_at = payload["iat"]
        expires_at = payload["exp"]
        if (
            version != ACCESS_TOKEN_VERSION
            or not isinstance(subject, str)
            or not isinstance(session_id, str)
            or not session_id
            or not isinstance(token_id, str)
            or not token_id
            or not isinstance(issued_at, int)
            or not isinstance(expires_at, int)
        ):
            raise ValueError("invalid claims")
        return AccessTokenClaims(
            user_id=int(subject),
            session_id=session_id,
            token_id=token_id,
            issued_at=datetime.fromtimestamp(issued_at, UTC),
            expires_at=datetime.fromtimestamp(expires_at, UTC),
        )
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        raise InvalidTokenError("Invalid or expired access token.") from None


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(REFRESH_TOKEN_BYTES)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def refresh_token_matches(token: str, token_hash: str) -> bool:
    return hmac.compare_digest(hash_refresh_token(token), token_hash)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(CSRF_TOKEN_BYTES)


def hash_csrf_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def csrf_token_matches(cookie_hash: str, header_token: str) -> bool:
    # sb_csrf intentionally carries the digest; the browser echoes that cookie
    # value in X-CSRF-Token. Hashing the header again would never match it.
    if not cookie_hash or not header_token:
        return False
    return hmac.compare_digest(cookie_hash, header_token)


_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def origin_allowed(origin: str | None, settings: Settings) -> bool:
    if not origin:
        return False
    if origin == settings.app_origin:
        return True
    if settings.is_production:
        return False
    # localhost and 127.0.0.1 are the same machine; accept either locally.
    try:
        actual, expected = urlparse(origin), urlparse(settings.app_origin)
        return (
            actual.scheme == expected.scheme
            and actual.port == expected.port
            and actual.hostname in _LOOPBACK_HOSTS
            and expected.hostname in _LOOPBACK_HOSTS
        )
    except ValueError:
        return False


def validate_origin(
    origin: str | None, settings: Settings, *, sec_fetch_site: str | None = None
) -> None:
    if not origin_allowed(origin, settings):
        raise CSRFInvalidError(
            f"This request did not come from the Securebox app. Open it at {settings.app_origin}."
        )
    if sec_fetch_site is not None and sec_fetch_site != "same-origin":
        raise CSRFInvalidError("Request site is not allowed.")


def validate_csrf(
    cookie_hash: str,
    header_token: str,
    origin: str | None,
    settings: Settings,
    *,
    sec_fetch_site: str | None = None,
) -> None:
    validate_origin(origin, settings, sec_fetch_site=sec_fetch_site)
    if not csrf_token_matches(cookie_hash, header_token):
        raise CSRFInvalidError("CSRF validation failed.")


@dataclass(frozen=True)
class CookieSpec:
    name: str
    value: str
    max_age: int
    path: str
    httponly: bool
    secure: bool
    samesite: SameSite

    def set_on(self, response: Response) -> None:
        response.set_cookie(
            key=self.name,
            value=self.value,
            max_age=self.max_age,
            path=self.path,
            httponly=self.httponly,
            secure=self.secure,
            samesite=self.samesite,
        )


def cookie_specs(
    settings: Settings,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> tuple[CookieSpec, CookieSpec, CookieSpec]:
    secure = bool(settings.cookie_secure)
    refresh_path = settings.auth_cookie_path
    return (
        CookieSpec(
            name=COOKIE_ACCESS,
            value=access_token,
            max_age=settings.access_token_ttl_seconds,
            path="/",
            httponly=True,
            secure=secure,
            samesite="lax",
        ),
        CookieSpec(
            name=COOKIE_REFRESH,
            value=refresh_token,
            max_age=settings.refresh_token_ttl_seconds,
            path=refresh_path,
            httponly=True,
            secure=secure,
            samesite="strict",
        ),
        CookieSpec(
            name=COOKIE_CSRF,
            value=hash_csrf_token(csrf_token),
            max_age=settings.csrf_token_ttl_seconds,
            path="/",
            httponly=False,
            secure=secure,
            samesite="strict",
        ),
    )


def apply_auth_cookies(
    response: Response,
    settings: Settings,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    for spec in cookie_specs(
        settings,
        access_token=access_token,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
    ):
        spec.set_on(response)


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    for spec in cookie_specs(
        settings,
        access_token="",
        refresh_token="",
        csrf_token="",
    ):
        response.delete_cookie(
            key=spec.name,
            path=spec.path,
            httponly=spec.httponly,
            secure=spec.secure,
            samesite=spec.samesite,
        )


def _fernet(settings: Settings) -> Fernet:
    if settings.github_credentials_key is None:
        raise ValueError("SECUREBOX_GITHUB_CREDENTIALS_KEY is not configured")
    return Fernet(settings.github_credentials_key.get_secret_value().encode("utf-8"))


def encrypt_github_token(token: str, settings: Settings) -> str:
    return _fernet(settings).encrypt(token.encode("utf-8")).decode("ascii")


def decrypt_github_token(ciphertext: str, settings: Settings) -> str:
    try:
        return _fernet(settings).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (FernetInvalidToken, UnicodeDecodeError):
        raise InvalidTokenError("Invalid encrypted credential.") from None
