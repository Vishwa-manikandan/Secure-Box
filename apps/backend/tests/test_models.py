from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select

from app.core.config import Settings
from app.db.models import (
    AuthRefreshToken,
    AuthSession,
    Finding,
    GitHubIntegration,
    Project,
    Scan,
    User,
)
from app.db.session import Database


def test_project_ownership_relationships_and_cascade(settings: Settings) -> None:
    database = Database(settings.database_url)
    database.create_all()
    now = datetime.now(UTC)
    scan_id = str(uuid4())

    user = User(username="owner", email="owner@example.test", password_hash="hash")
    project = Project(
        owner=user,
        name="sample",
        source_type="local",
        repository_path="/tmp/sample",
        repository_name="sample",
    )
    scan = Scan(
        id=scan_id,
        project=project,
        target="/tmp/sample",
        target_name="sample",
        status="completed",
    )
    scan.findings = [
        Finding(
            rule_id="SECRET-AWS-ACCESS-KEY",
            title="AWS access key ID",
            severity="critical",
            category="secret",
            path="app.py",
            line=1,
            column=1,
            snippet="[REDACTED]",
            fingerprint="abc123",
            cwe="CWE-798",
            remediation="Rotate and remove.",
        )
    ]
    auth_session = AuthSession(user=user, expires_at=now + timedelta(minutes=15))
    refresh_token = AuthRefreshToken(
        session=auth_session,
        token_hash="token-hash",
        family_id=str(uuid4()),
        expires_at=now + timedelta(days=7),
    )
    github = GitHubIntegration(
        owner=user,
        github_user_id="12345",
        github_user_login="owner",
        encrypted_token="ciphertext",
    )

    with database.session() as session:
        session.add_all([user, auth_session, refresh_token, github])
        session.commit()
        user_id = user.id
        project_id = project.id

    with database.session() as session:
        loaded = session.get(Project, project_id)
        assert loaded is not None
        assert loaded.owner_id == user_id
        assert loaded.owner.username == "owner"
        assert loaded.scans[0].id == scan_id
        assert loaded.scans[0].scan_type == "full"
        assert loaded.scans[0].findings[0].rule_id == "SECRET-AWS-ACCESS-KEY"
        assert session.get(GitHubIntegration, github.id).github_user_login == "owner"
        assert session.scalar(select(func.count()).select_from(AuthSession)) == 1
        assert session.scalar(select(func.count()).select_from(AuthRefreshToken)) == 1

    with database.session() as session:
        loaded = session.get(Project, project_id)
        assert loaded is not None
        session.delete(loaded)

    with database.session() as session:
        assert session.get(Scan, scan_id) is None
        assert session.scalar(select(func.count()).select_from(Finding)) == 0

    database.dispose()


def test_new_tables_are_created_by_metadata(settings: Settings) -> None:
    database = Database(settings.database_url)
    database.create_all()
    with database.engine.connect() as connection:
        tables = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    database.dispose()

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
