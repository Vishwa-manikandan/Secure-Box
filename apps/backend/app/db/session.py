"""Database engine and session management."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, event, inspect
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
        # FastAPI runs up to 40 requests at once, each with its own connection,
        # and the scan workers need some too. A smaller pool makes them queue, and
        # connections above pool_size are opened anew each time.
        pool = {} if ":memory:" in url else {"pool_size": 40, "max_overflow": 10}
        self.engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args, **pool)
        if url.startswith("sqlite"):
            event.listen(self.engine, "connect", self._configure_sqlite)
        self._session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False, autoflush=False
        )

    @staticmethod
    def _configure_sqlite(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            # Lets people read while a scan is being saved.
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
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

    def require_current_schema(self) -> None:
        """Fail at startup, not mid-request, when migrations were not applied."""
        inspector = inspect(self.engine)
        existing = set(inspector.get_table_names())
        for table in Base.metadata.sorted_tables:
            columns = (
                {column["name"] for column in inspector.get_columns(table.name)}
                if table.name in existing
                else set()
            )
            if not columns.issuperset(column.name for column in table.columns):
                raise RuntimeError(
                    f"The database schema is out of date (table '{table.name}'). "
                    "Run 'alembic upgrade head' and start the API again."
                )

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
