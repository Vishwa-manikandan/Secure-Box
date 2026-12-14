from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.auth import (
    create_auth_session,
    revoke_refresh_family,
    revoke_session,
    rotate_refresh_token,
    session_is_active,
)
from app.core.config import Settings
from app.core.errors import InvalidTokenError, SessionRevokedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_refresh_token,
)
from app.db.models import AuthRefreshToken, AuthSession, User
from app.db.session import Database


def _database(settings: Settings) -> Database:
    database = Database(settings.database_url)
    database.create_all()
    return database


def test_access_token_round_trip_preserves_claims(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    token = create_access_token(42, "session-id", settings)
    claims = decode_access_token(token, settings)

    assert claims.user_id == 42
    assert claims.session_id == "session-id"
    assert claims.token_id
    assert claims.expires_at > claims.issued_at


def test_access_token_rejects_expired_tampered_and_wrong_context(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    now = datetime.now(UTC)
    expired = create_access_token(
        42,
        "session-id",
        settings,
        now=now - timedelta(seconds=settings.access_token_ttl_seconds + 30),
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(expired, settings)

    valid = create_access_token(42, "session-id", settings)
    tampered = valid[:-1] + ("A" if valid[-1] != "A" else "B")
    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered, settings)

    wrong_issuer = make_settings(secret_key="x" * 32, jwt_issuer="another-service")
    with pytest.raises(InvalidTokenError):
        decode_access_token(valid, wrong_issuer)

    wrong_audience = make_settings(secret_key="x" * 32, jwt_audience="another-audience")
    with pytest.raises(InvalidTokenError):
        decode_access_token(valid, wrong_audience)


def test_session_creation_rotation_and_revocation(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    database = _database(settings)
    try:
        with database.session() as db:
            user = User(username="rotation-user", password_hash="!")
            db.add(user)
            db.flush()
            issued = create_auth_session(db, user.id, settings)
            old_refresh = issued.refresh_token
            old_hash = hash_refresh_token(old_refresh)
            assert (
                decode_access_token(issued.access_token, settings).session_id == issued.session.id
            )
            assert issued.csrf_token
            db.commit()

        with database.session() as db:
            rotated = rotate_refresh_token(db, old_refresh, settings)
            assert rotated.session.id == issued.session.id
            assert rotated.refresh_token != old_refresh
            assert (
                decode_access_token(rotated.access_token, settings).session_id == issued.session.id
            )

            old_token = db.scalar(
                select(AuthRefreshToken).where(AuthRefreshToken.token_hash == old_hash)
            )
            replacement = db.scalar(
                select(AuthRefreshToken).where(
                    AuthRefreshToken.token_hash == hash_refresh_token(rotated.refresh_token)
                )
            )
            assert old_token is not None
            assert old_token.used_at is not None
            assert old_token.replaced_by_id == replacement.id
            assert replacement is not None
            assert replacement.family_id == old_token.family_id
            db.commit()

        with database.session() as db:
            assert revoke_session(db, issued.session.id, commit=True)

        with database.session() as db:
            stored_session = db.get(AuthSession, issued.session.id)
            assert stored_session is not None
            assert not session_is_active(stored_session)
            tokens = db.scalars(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == issued.session.id)
            ).all()
            assert tokens
            assert all(token.revoked_at is not None for token in tokens)
    finally:
        database.dispose()


def test_refresh_token_reuse_revokes_the_entire_family(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    database = _database(settings)
    try:
        with database.session() as db:
            user = User(username="reuse-user", password_hash="!")
            db.add(user)
            db.flush()
            issued = create_auth_session(db, user.id, settings)
            raw_refresh = issued.refresh_token
            session_id = issued.session.id
            db.commit()

        with database.session() as db:
            rotate_refresh_token(db, raw_refresh, settings)
            db.commit()

        with pytest.raises(SessionRevokedError), database.session() as db:
            rotate_refresh_token(db, raw_refresh, settings)

        with database.session() as db:
            stored_session = db.get(AuthSession, session_id)
            assert stored_session is not None
            assert stored_session.revoked_at is not None
            tokens = db.scalars(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            ).all()
            assert tokens
            assert all(token.revoked_at is not None for token in tokens)
    finally:
        database.dispose()


def test_reuse_revocation_does_not_commit_unrelated_work(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    database = _database(settings)
    try:
        with database.session() as db:
            user = User(username="reuse-unrelated-user", password_hash="!")
            db.add(user)
            db.flush()
            issued = create_auth_session(db, user.id, settings)
            raw_refresh = issued.refresh_token
            session_id = issued.session.id

        with database.session() as db:
            rotate_refresh_token(db, raw_refresh, settings)

        with pytest.raises(SessionRevokedError), database.session() as db:
            db.add(User(username="must-not-commit", password_hash="!"))
            rotate_refresh_token(db, raw_refresh, settings)

        with database.session() as db:
            assert db.scalar(select(User).where(User.username == "must-not-commit")) is None
            stored_session = db.get(AuthSession, session_id)
            assert stored_session is not None
            assert stored_session.revoked_at is not None
            tokens = db.scalars(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            ).all()
            assert tokens
            assert all(token.revoked_at is not None for token in tokens)
    finally:
        database.dispose()


def test_revoke_session_commit_true_survives_caller_rollback(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    database = _database(settings)
    try:
        with database.session() as db:
            user = User(username="commit-session-user", password_hash="!")
            db.add(user)
            db.flush()
            issued = create_auth_session(db, user.id, settings)
            session_id = issued.session.id
            db.commit()

        with database.session() as db:
            assert revoke_session(db, session_id, commit=True)
            db.rollback()

        with database.session() as db:
            stored_session = db.get(AuthSession, session_id)
            assert stored_session is not None
            assert stored_session.revoked_at is not None
            tokens = db.scalars(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            ).all()
            assert tokens
            assert all(token.revoked_at is not None for token in tokens)
    finally:
        database.dispose()


def test_revoke_session_commit_false_is_caller_owned(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    database = _database(settings)
    try:
        with database.session() as db:
            user = User(username="caller-owned-session-user", password_hash="!")
            db.add(user)
            db.flush()
            issued = create_auth_session(db, user.id, settings)
            session_id = issued.session.id
            db.commit()

        with database.session() as db:
            assert revoke_session(db, session_id, commit=False)
            db.rollback()

        with database.session() as db:
            stored_session = db.get(AuthSession, session_id)
            assert stored_session is not None
            assert stored_session.revoked_at is None
            tokens = db.scalars(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            ).all()
            assert tokens
            assert all(token.revoked_at is None for token in tokens)
    finally:
        database.dispose()


def test_revoke_refresh_family_commit_true_survives_caller_rollback(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    database = _database(settings)
    try:
        with database.session() as db:
            user = User(username="commit-family-user", password_hash="!")
            db.add(user)
            db.flush()
            issued = create_auth_session(db, user.id, settings)
            session_id = issued.session.id
            raw_refresh = issued.refresh_token
            db.commit()

        with database.session() as db:
            rotate_refresh_token(db, raw_refresh, settings)
            db.commit()

        with database.session() as db:
            token = db.scalar(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            )
            assert token is not None
            assert revoke_refresh_family(db, token.family_id, commit=True)
            db.rollback()

        with database.session() as db:
            stored_session = db.get(AuthSession, session_id)
            assert stored_session is not None
            assert stored_session.revoked_at is not None
            tokens = db.scalars(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            ).all()
            assert tokens
            assert all(token.revoked_at is not None for token in tokens)
    finally:
        database.dispose()


def test_revoke_refresh_family_commit_false_is_caller_owned(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(secret_key="x" * 32)
    database = _database(settings)
    try:
        with database.session() as db:
            user = User(username="caller-owned-family-user", password_hash="!")
            db.add(user)
            db.flush()
            issued = create_auth_session(db, user.id, settings)
            session_id = issued.session.id
            raw_refresh = issued.refresh_token
            db.commit()

        with database.session() as db:
            rotate_refresh_token(db, raw_refresh, settings)
            db.commit()

        with database.session() as db:
            token = db.scalar(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            )
            assert token is not None
            assert revoke_refresh_family(db, token.family_id, commit=False)
            db.rollback()

        with database.session() as db:
            stored_session = db.get(AuthSession, session_id)
            assert stored_session is not None
            assert stored_session.revoked_at is None
            tokens = db.scalars(
                select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
            ).all()
            assert tokens
            assert all(token.revoked_at is None for token in tokens)
    finally:
        database.dispose()


def test_expired_session_is_not_active() -> None:
    session = AuthSession(
        user_id=1,
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    assert not session_is_active(session)
