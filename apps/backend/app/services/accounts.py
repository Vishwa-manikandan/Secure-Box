"""User accounts: registration, credential checks and profile changes."""

from __future__ import annotations

import re
import threading
import time
from collections import deque

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    TooManyAttemptsError,
    WeakPasswordError,
)
from app.core.security import hash_password, validate_password_strength, verify_password
from app.db.models import AuthSession, User, utcnow

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_TRACKED_KEYS = 10_000

# Verified when the account does not exist, so both paths cost the same.
_DUMMY_HASH = hash_password("securebox-timing-placeholder")


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 150 or not _EMAIL.match(email):
        raise ValueError("Enter a valid email address.")
    return email


class LoginThrottle:
    """Sliding-window limit on failed sign-ins per account.

    State is in memory because the API runs as one process (the scan runner has
    the same requirement).
    """

    def __init__(self, max_failures: int, window_seconds: float) -> None:
        self.max_failures = max_failures
        self.window = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> deque[float]:
        entries = self._failures.get(key, deque())
        while entries and now - entries[0] > self.window:
            entries.popleft()
        if not entries:
            self._failures.pop(key, None)
        return entries

    def check(self, key: str) -> None:
        with self._lock:
            blocked = len(self._recent(key, time.monotonic())) >= self.max_failures
        if blocked:
            raise TooManyAttemptsError(
                "Too many failed sign-in attempts. Wait a few minutes and try again."
            )

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            entries = self._recent(key, now)
            entries.append(now)
            if key not in self._failures and len(self._failures) >= MAX_TRACKED_KEYS:
                self._failures.pop(next(iter(self._failures)))
            self._failures[key] = entries

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


class AccountService:
    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings

    def _check_strength(self, password: str) -> None:
        try:
            validate_password_strength(password, settings=self.settings)
        except ValueError as exc:
            message = str(exc)
            raise WeakPasswordError(f"{message[0].upper()}{message[1:]}.") from exc

    def register(self, email: str, display_name: str, password: str) -> User:
        self._check_strength(password)
        user = User(
            username=email,
            email=email,
            display_name=display_name,
            password_hash=hash_password(password),
        )
        self.session.add(user)
        try:
            self.session.flush()
        except IntegrityError as exc:
            self.session.rollback()
            raise EmailAlreadyRegisteredError(
                "An account with this email already exists. Sign in instead."
            ) from exc
        return user

    def authenticate(self, email: str, password: str) -> User:
        user = self.session.scalar(select(User).where(User.email == email))
        valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
        if user is None or not valid or not user.is_active:
            raise InvalidCredentialsError("The email or password is incorrect.")
        return user

    def require_password(self, user: User, password: str) -> None:
        if not verify_password(password, user.password_hash):
            raise InvalidCredentialsError("The current password is incorrect.")

    def set_password(self, user: User, password: str) -> None:
        """Change the password and sign out every existing session."""
        self._check_strength(password)
        user.password_hash = hash_password(password)
        for row in self.session.scalars(
            select(AuthSession).where(
                AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)
            )
        ):
            row.revoked_at = utcnow()
        self.session.flush()
