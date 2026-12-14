"""Database engine and session management."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base


class Database:
    """Thin wrapper around a SQLAlchemy engine.

    The URL is the only thing that changes between SQLite and PostgreSQL, which
    keeps the persistence layer portable.
    """

    def __init__(self, url: str) -> None:
        if url.startswith("sqlite"):
            self._ensure_sqlite_directory(url)
        connect_args = (
            {"check_same_thread": False, "timeout": 30} if url.startswith("sqlite") else {}
        )
        self.engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
        if url.startswith("sqlite"):
            event.listen(self.engine, "connect", self._enable_sqlite_foreign_keys)
        self._session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False, autoflush=False
        )

    @staticmethod
    def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    @staticmethod
    def _ensure_sqlite_directory(url: str) -> None:
        if "///" not in url:
            return
        raw = url.split("///", 1)[1]
        if not raw or raw == ":memory:" or raw.startswith("file:"):
            return
        Path(raw).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        self.engine.dispose()
