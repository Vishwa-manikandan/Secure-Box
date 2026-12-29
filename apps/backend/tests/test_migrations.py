from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app.core.config import get_settings

BACKEND_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def migration_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[Config, Path]]:
    database_path = tmp_path / "migration.db"
    database_url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("SECUREBOX_DATABASE_URL", database_url)
    monkeypatch.setenv("SECUREBOX_ENVIRONMENT", "test")
    monkeypatch.setenv("SECUREBOX_SCAN_ROOTS", str(tmp_path))
    get_settings.cache_clear()

    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    yield config, database_path
    get_settings.cache_clear()


def _seed_legacy_scan(database_path: Path, scan_id: str, target: str) -> None:
    now = datetime.now(UTC).isoformat()
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO scans
                (id, label, target, target_name, status, created_at, completed_at,
                 duration_ms, files_discovered, files_scanned, files_skipped,
                 findings_count, severity_counts, coverage, error)
            VALUES
                (?, ?, ?, ?, 'completed', ?, ?, 12, 1, 1, 0, 1, '{}', '{}', NULL)
            """,
            (scan_id, "legacy", target, "legacy-target", now, now),
        )
        connection.execute(
            """
            INSERT INTO findings
                (scan_id, rule_id, title, severity, category, path, line, column,
                 snippet, fingerprint, cwe, remediation)
            VALUES
                (?, 'SECRET-AWS-ACCESS-KEY', 'AWS access key ID', 'critical', 'secret',
                 'app.py', 1, 1, '[REDACTED]', 'abc123', 'CWE-798', 'Rotate and remove.')
            """,
            (scan_id,),
        )


def test_empty_database_upgrades_to_head(migration_config: tuple[Config, Path]) -> None:
    config, database_path = migration_config
    command.upgrade(config, "head")

    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert {
            "users",
            "auth_sessions",
            "auth_refresh_tokens",
            "projects",
            "github_integrations",
            "scans",
            "findings",
            "active_scans",
            "remediations",
            "scan_comparisons",
        }.issubset(tables)
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0


def _unique_index_columns(connection: sqlite3.Connection, table: str) -> set[tuple[str, ...]]:
    columns: set[tuple[str, ...]] = set()
    for index in connection.execute(f"PRAGMA index_list('{table}')").fetchall():
        if index[2]:
            columns.add(
                tuple(row[2] for row in connection.execute(f"PRAGMA index_info('{index[1]}')"))
            )
    return columns


def test_migrated_unique_constraints_and_foreign_keys(
    migration_config: tuple[Config, Path],
) -> None:
    config, database_path = migration_config
    command.upgrade(config, "head")

    with sqlite3.connect(database_path) as connection:
        assert ("username",) in _unique_index_columns(connection, "users")
        assert ("email",) in _unique_index_columns(connection, "users")
        assert ("token_hash",) in _unique_index_columns(connection, "auth_refresh_tokens")
        assert ("owner_id", "repository_path") in _unique_index_columns(connection, "projects")
        assert ("owner_id", "github_user_id") in _unique_index_columns(
            connection, "github_integrations"
        )

        foreign_keys = {
            (row[2], row[3], row[4], row[6])
            for row in connection.execute("PRAGMA foreign_key_list('scans')")
        }
        assert ("projects", "project_id", "id", "CASCADE") in foreign_keys
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("INSERT INTO users (username, password_hash) VALUES ('fk-user', '!')")
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO projects (owner_id, name, source_type, repository_path)
                VALUES (999999, 'invalid', 'local', '/tmp/invalid')
                """
            )


def test_legacy_backfill_and_reversible_downgrade(
    migration_config: tuple[Config, Path],
) -> None:
    config, database_path = migration_config
    command.upgrade(config, "0001_initial")
    _seed_legacy_scan(database_path, "scan-one", "workspace/sample")
    _seed_legacy_scan(database_path, "scan-two", "workspace/sample")

    command.upgrade(config, "head")

    with sqlite3.connect(database_path) as connection:
        legacy = connection.execute(
            "SELECT id, username, is_active FROM users WHERE username = 'legacy'"
        ).fetchone()
        assert legacy is not None
        assert legacy[1] == "legacy"
        assert legacy[2] == 0

        projects = connection.execute(
            "SELECT id, owner_id, name, source_type, repository_path FROM projects"
        ).fetchall()
        assert len(projects) == 1
        assert projects[0][1] == legacy[0]
        assert projects[0][2] == "legacy-target"
        assert projects[0][3] == "local"
        assert projects[0][4] == "workspace/sample"

        scans = connection.execute(
            "SELECT id, project_id, scan_type FROM scans ORDER BY id"
        ).fetchall()
        assert [row[0] for row in scans] == ["scan-one", "scan-two"]
        assert {row[1] for row in scans} == {projects[0][0]}
        assert {row[2] for row in scans} == {"full"}

    command.downgrade(config, "0001_initial")

    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert "projects" not in tables
        assert "users" not in tables
        assert "auth_sessions" not in tables
        assert "auth_refresh_tokens" not in tables
        assert "github_integrations" not in tables

        columns = {row[1] for row in connection.execute("PRAGMA table_info(scans)")}
        assert "project_id" not in columns
        assert "scan_type" not in columns
        assert "queued_at" not in columns
        assert "cancelled_at" not in columns
        assert "commit_sha" not in columns
        assert "branch" not in columns
        assert "remediations" not in tables
        assert "scan_comparisons" not in tables
        project_columns = {row[1] for row in connection.execute("PRAGMA table_info(projects)")}
        assert "last_commit_sha" not in project_columns
        assert "last_synced_at" not in project_columns
        finding_columns = {row[1] for row in connection.execute("PRAGMA table_info(findings)")}
        assert "confidence" not in finding_columns
        assert connection.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 2

    command.upgrade(config, "head")

    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 2
        confidence = connection.execute("SELECT confidence FROM findings").fetchall()
        assert {row[0] for row in confidence} == {80}
        assert (
            connection.execute("SELECT COUNT(*) FROM scans WHERE project_id IS NULL").fetchone()[0]
            == 0
        )
