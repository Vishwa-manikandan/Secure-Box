"""Single-use links sent by email: confirm an address, set a new password."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import Literal

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import LinkInvalidError
from app.core.security import ensure_utc
from app.db.models import AccountToken, User, utcnow
from app.services.accounts import AccountService
from app.services.mailer import Mailer

Purpose = Literal["verify", "reset"]

LIFETIME: dict[Purpose, timedelta] = {
    "verify": timedelta(days=3),
    "reset": timedelta(hours=1),
}
# An address gets at most this many emails of one kind in an hour.
MAX_PER_HOUR = 4

SUBJECT: dict[Purpose, str] = {
    "verify": "Confirm your email address for Securebox",
    "reset": "Set a new Securebox password",
}
BODY: dict[Purpose, str] = {
    "verify": (
        "Hello,\n\nopen this link to confirm your email address. It works for 3 days.\n\n"
        "{link}\n\nIf you did not create a Securebox account, ignore this email.\n"
    ),
    "reset": (
        "Hello,\n\nopen this link to set a new password. It works once, for 1 hour.\n\n"
        "{link}\n\nIf you did not ask for this, ignore this email. Your password stays the same.\n"
    ),
}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class AccountLinks:
    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings

    def send(self, user: User, purpose: Purpose, mailer: Mailer) -> bool:
        """Email a new link. ``False`` when the address had too many already."""
        if not user.email:
            return False
        now = utcnow()
        recent = self.session.scalar(
            select(func.count())
            .select_from(AccountToken)
            .where(
                AccountToken.user_id == user.id,
                AccountToken.purpose == purpose,
                AccountToken.created_at > now - timedelta(hours=1),
            )
        )
        if (recent or 0) >= MAX_PER_HOUR:
            return False
        self.session.execute(
            delete(AccountToken).where(
                AccountToken.user_id == user.id, AccountToken.expires_at < now - timedelta(days=1)
            )
        )
        token = secrets.token_urlsafe(32)
        self.session.add(
            AccountToken(
                user_id=user.id,
                purpose=purpose,
                token_hash=_hash(token),
                expires_at=now + LIFETIME[purpose],
            )
        )
        self.session.commit()
        # After "#", so the token never reaches a server log or another site.
        link = f"{self.settings.app_origin}/{purpose}#{token}"
        mailer.send(user.email, SUBJECT[purpose], BODY[purpose].format(link=link))
        return True

    def verify(self, token: str) -> User:
        user = self._use(token, "verify")
        self._confirm(user)
        self.session.commit()
        return user

    def reset(self, token: str, password: str) -> User:
        user = self._use(token, "reset")
        # A weak password raises here and leaves the link usable.
        AccountService(self.session, self.settings).set_password(user, password)
        # Opening the link proves that the person reads this mailbox.
        self._confirm(user)
        self.session.execute(
            update(AccountToken)
            .where(AccountToken.user_id == user.id, AccountToken.used_at.is_(None))
            .values(used_at=utcnow())
        )
        self.session.commit()
        return user

    @staticmethod
    def _confirm(user: User) -> None:
        user.email_verified_at = user.email_verified_at or utcnow()

    def _use(self, token: str, purpose: Purpose) -> User:
        row = self.session.scalar(
            select(AccountToken)
            .where(AccountToken.token_hash == _hash(token), AccountToken.purpose == purpose)
            .with_for_update()
        )
        user = self.session.get(User, row.user_id) if row is not None else None
        if (
            row is None
            or user is None
            or not user.is_active
            or row.used_at is not None
            or ensure_utc(row.expires_at) <= utcnow()
        ):
            raise LinkInvalidError("This link is no longer valid. Ask for a new one.")
        row.used_at = utcnow()
        return user
