from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import select, text
from sqlalchemy.sql.selectable import Select

from app.core.auth import (
    IssuedSession,
    create_auth_session,
    revoke_session,
    rotate_refresh_token,
)
from app.core.config import Settings
from app.core.errors import SessionRevokedError
from app.db.models import AuthRefreshToken, AuthSession, Base, User
from app.db.session import Database

pytestmark = pytest.mark.postgres


@pytest.fixture
def postgres_database(
    make_settings: Callable[..., Settings],
) -> Iterator[tuple[Database, Settings]]:
    url = os.environ.get("SECUREBOX_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("SECUREBOX_TEST_POSTGRES_URL is not set")
    if "test" not in url.lower():
        pytest.fail("SECUREBOX_TEST_POSTGRES_URL must name a test database")

    settings = make_settings(database_url=url, secret_key="x" * 32)
    database = Database(settings.database_url)
    Base.metadata.drop_all(database.engine)
    database.create_all()
    try:
        yield database, settings
    finally:
        database.dispose()


def _seed_rotation(database: Database, settings: Settings) -> tuple[str, str]:
    with database.session() as db:
        user = User(username="postgres-rotation-user", password_hash="!")
        db.add(user)
        db.flush()
        issued = create_auth_session(db, user.id, settings)
        return issued.refresh_token, issued.session.id


def _wait_for_blocked_token_query(database: Database, *, timeout: float = 8.0) -> None:
    deadline = time.monotonic() + timeout
    with database.engine.connect() as monitor:
        while time.monotonic() < deadline:
            waiting = monitor.scalar(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE state = 'active' AND wait_event_type = 'Lock' "
                    "AND (query LIKE '%auth_refresh_tokens%' "
                    "OR query LIKE '%auth_sessions%')"
                )
            )
            if waiting:
                return
            monitor.rollback()
            time.sleep(0.05)
    raise AssertionError("the competing rotation never waited on a database lock")


def _run_rotation_race(
    database: Database,
    settings: Settings,
    raw_refresh: str,
) -> list[object]:
    started = threading.Event()
    outcome: list[object] = []

    def contender() -> None:
        contender_db = Database(settings.database_url)
        try:
            with contender_db.session() as db:
                started.set()
                try:
                    outcome.append(rotate_refresh_token(db, raw_refresh, settings))
                except SessionRevokedError as exc:
                    outcome.append(exc)
        finally:
            contender_db.dispose()

    thread = threading.Thread(target=contender, name="refresh-contender")
    with database.session() as db:
        winner = rotate_refresh_token(db, raw_refresh, settings)
        assert winner.refresh_token != raw_refresh
        thread.start()
        assert started.wait(timeout=5)
        _wait_for_blocked_token_query(database)

    thread.join(timeout=15)
    assert not thread.is_alive()
    return outcome


def _assert_family_revoked(database: Database, session_id: str, *, min_tokens: int = 2) -> None:
    with database.session() as db:
        stored_session = db.get(AuthSession, session_id)
        assert stored_session is not None
        assert stored_session.revoked_at is not None
        tokens = db.scalars(
            select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
        ).all()
        assert len(tokens) >= min_tokens
        assert all(token.revoked_at is not None for token in tokens)


def test_postgres_rotation_serializes_and_reuse_revocation_is_durable(
    postgres_database: tuple[Database, Settings],
) -> None:
    database, settings = postgres_database
    raw_refresh, session_id = _seed_rotation(database, settings)

    outcome = _run_rotation_race(database, settings, raw_refresh)

    assert len(outcome) == 1
    assert isinstance(outcome[0], SessionRevokedError)
    _assert_family_revoked(database, session_id)


def test_postgres_negative_control_without_row_lock_is_reproducible(
    postgres_database: tuple[Database, Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database, settings = postgres_database
    raw_refresh, _ = _seed_rotation(database, settings)

    def no_lock(select_statement: Select, *args: object, **kwargs: object) -> Select:
        return select_statement

    monkeypatch.setattr(Select, "with_for_update", no_lock)
    outcome = _run_rotation_race(database, settings, raw_refresh)

    assert len(outcome) == 1
    assert isinstance(outcome[0], IssuedSession)


def test_postgres_revoke_and_rotate_do_not_deadlock(
    postgres_database: tuple[Database, Settings],
) -> None:
    database, settings = postgres_database
    raw_refresh, session_id = _seed_rotation(database, settings)
    barrier = threading.Barrier(2)
    outcomes: dict[str, object] = {}

    def run(name: str, action: Callable[[object], object]) -> None:
        local = Database(settings.database_url)
        try:
            with local.session() as db:
                barrier.wait(timeout=5)
                try:
                    outcomes[name] = action(db)
                except SessionRevokedError as exc:
                    outcomes[name] = exc
        finally:
            local.dispose()

    revoke_thread = threading.Thread(
        target=run,
        args=("revoke", lambda db: revoke_session(db, session_id, commit=True)),
        name="revoke-contender",
    )
    rotate_thread = threading.Thread(
        target=run,
        args=("rotate", lambda db: rotate_refresh_token(db, raw_refresh, settings)),
        name="rotate-contender",
    )
    revoke_thread.start()
    rotate_thread.start()
    revoke_thread.join(timeout=15)
    rotate_thread.join(timeout=15)

    assert not revoke_thread.is_alive()
    assert not rotate_thread.is_alive()
    assert "revoke" in outcomes
    assert "rotate" in outcomes
    assert not isinstance(outcomes["revoke"], Exception)
    assert isinstance(outcomes["rotate"], (IssuedSession, SessionRevokedError))
    _assert_family_revoked(
        database,
        session_id,
        min_tokens=2 if isinstance(outcomes["rotate"], IssuedSession) else 1,
    )

    with database.session() as db:
        stored_session = db.get(AuthSession, session_id)
        assert stored_session is not None
        assert stored_session.revoked_at is not None
        tokens = db.scalars(
            select(AuthRefreshToken).where(AuthRefreshToken.session_id == session_id)
        ).all()
        assert tokens
        assert all(token.revoked_at is not None for token in tokens)
