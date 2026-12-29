"""Authentication session and refresh-token infrastructure.

No routes or request dependencies are defined here; ``app.api.routes.auth``
composes these helpers into login, refresh and logout endpoints.

Successful rotations are flushed for the caller to commit. Terminal rejection
paths commit their revocations before raising so an endpoint rollback cannot
restore a reused token family. Direct revocation helpers require an explicit
``commit`` decision: true owns the transaction, false leaves it to the caller.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import InvalidTokenError, SessionRevokedError
from app.core.security import (
    create_access_token,
    ensure_utc,
    generate_csrf_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.db.models import AuthRefreshToken, AuthSession


@dataclass(frozen=True)
class IssuedSession:
    session: AuthSession
    access_token: str
    refresh_token: str
    csrf_token: str


def session_is_active(session: AuthSession, *, now: datetime | None = None) -> bool:
    current = ensure_utc(now or datetime.now(UTC))
    return session.revoked_at is None and ensure_utc(session.expires_at) > current


def _run_terminal_revocation(
    db: Session,
    revoke: Callable[[Session], None],
) -> None:
    """Commit terminal revocation without committing the caller's work.

    The caller's transaction is rolled back and a separate session commits the
    security-critical revocation. This keeps an unrelated pending write from
    being committed during a reuse or inactive-session rejection.
    """
    bind = db.get_bind()
    db.rollback()
    with Session(bind=bind, expire_on_commit=False) as revocation_db:
        revoke(revocation_db)
        revocation_db.commit()


def create_auth_session(
    db: Session,
    user_id: int,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> IssuedSession:
    current = ensure_utc(now or datetime.now(UTC))
    session = AuthSession(
        user_id=user_id,
        created_at=current,
        expires_at=current + timedelta(seconds=settings.refresh_token_ttl_seconds),
    )
    db.add(session)
    db.flush()

    refresh_token = generate_refresh_token()
    token = AuthRefreshToken(
        session_id=session.id,
        token_hash=hash_refresh_token(refresh_token),
        family_id=str(uuid4()),
        expires_at=session.expires_at,
    )
    db.add(token)
    db.flush()

    return IssuedSession(
        session=session,
        access_token=create_access_token(user_id, session.id, settings, now=current),
        refresh_token=refresh_token,
        csrf_token=generate_csrf_token(),
    )


def rotate_refresh_token(
    db: Session,
    refresh_token: str,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> IssuedSession:
    current = ensure_utc(now or datetime.now(UTC))
    initial_token = db.scalar(
        select(AuthRefreshToken).where(
            AuthRefreshToken.token_hash == hash_refresh_token(refresh_token)
        )
    )
    if initial_token is None:
        raise InvalidTokenError("Invalid refresh token.")
    token_id = initial_token.id
    session_id = initial_token.session_id

    # Session-first locking serializes both rotation and revocation, so a
    # logout cannot deadlock with refresh or miss a newly inserted replacement.
    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    token = db.scalar(
        select(AuthRefreshToken)
        .where(AuthRefreshToken.id == token_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if token is None:
        raise InvalidTokenError("Invalid refresh token.")

    if (
        token.used_at is not None
        or token.revoked_at is not None
        or token.replaced_by_id is not None
    ):
        family_id = token.family_id

        def revoke_family(revocation_db: Session) -> None:
            revoke_refresh_family(revocation_db, family_id, now=current, commit=False)

        _run_terminal_revocation(db, revoke_family)
        raise SessionRevokedError("Refresh token reuse detected.")

    if ensure_utc(token.expires_at) <= current:
        token_id = token.id

        def revoke_expired(revocation_db: Session) -> None:
            stored = revocation_db.get(AuthRefreshToken, token_id)
            if stored is not None:
                stored.revoked_at = current

        _run_terminal_revocation(db, revoke_expired)
        raise InvalidTokenError("Invalid refresh token.")

    if session is None or not session_is_active(session, now=current):

        def revoke_inactive(revocation_db: Session) -> None:
            stored = revocation_db.get(AuthRefreshToken, token_id)
            if stored is not None:
                stored.revoked_at = current
            if session_id is not None:
                revoke_session(revocation_db, session_id, now=current, commit=False)

        _run_terminal_revocation(db, revoke_inactive)
        raise SessionRevokedError("Session has been revoked or expired.")

    token.used_at = current
    new_refresh_token = generate_refresh_token()
    session_expiry = ensure_utc(session.expires_at)
    refresh_expiry = min(
        current + timedelta(seconds=settings.refresh_token_ttl_seconds),
        session_expiry,
    )
    replacement = AuthRefreshToken(
        session_id=session.id,
        token_hash=hash_refresh_token(new_refresh_token),
        family_id=token.family_id,
        expires_at=refresh_expiry,
    )
    db.add(replacement)
    db.flush()
    token.replaced_by_id = replacement.id
    db.flush()

    return IssuedSession(
        session=session,
        access_token=create_access_token(session.user_id, session.id, settings, now=current),
        refresh_token=new_refresh_token,
        csrf_token=generate_csrf_token(),
    )


def revoke_refresh_family(
    db: Session,
    family_id: str,
    *,
    now: datetime | None = None,
    commit: bool,
) -> int:
    current = ensure_utc(now or datetime.now(UTC))
    initial_tokens = db.scalars(
        select(AuthRefreshToken).where(AuthRefreshToken.family_id == family_id)
    ).all()
    # Lock sessions before tokens, then re-read the family under the session
    # locks. This matches rotate_refresh_token() and revoke_session().
    for session_id in sorted({token.session_id for token in initial_tokens}):
        session = db.scalar(
            select(AuthSession)
            .where(AuthSession.id == session_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if session is not None and session.revoked_at is None:
            session.revoked_at = current
    tokens = db.scalars(
        select(AuthRefreshToken)
        .where(AuthRefreshToken.family_id == family_id)
        .order_by(AuthRefreshToken.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    revoked = 0
    for token in tokens:
        if token.revoked_at is None:
            token.revoked_at = current
            revoked += 1
    if commit:
        db.commit()
    else:
        db.flush()
    return revoked


def revoke_session(
    db: Session,
    session_id: str,
    *,
    now: datetime | None = None,
    commit: bool,
) -> bool:
    current = ensure_utc(now or datetime.now(UTC))
    # Session-first locking matches rotation and prevents missing a token that a
    # concurrent rotation inserts while logout waits for its locks.
    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if session is None or session.revoked_at is not None:
        return False
    tokens = db.scalars(
        select(AuthRefreshToken)
        .where(AuthRefreshToken.session_id == session_id)
        .order_by(AuthRefreshToken.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    session.revoked_at = current
    for token in tokens:
        if token.revoked_at is None:
            token.revoked_at = current
    if commit:
        db.commit()
    else:
        db.flush()
    return True
