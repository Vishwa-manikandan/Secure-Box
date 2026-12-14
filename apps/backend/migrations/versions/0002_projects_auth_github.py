"""Projects, auth sessions, GitHub integrations, and scan ownership.

Revision ID: 0002_projects_auth_github
Revises: 0001_initial
Create Date: 2026-11-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_projects_auth_github"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])

    op.create_table(
        "auth_refresh_tokens",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "session_id",
            sa.String(length=36),
            sa.ForeignKey("auth_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("family_id", sa.String(length=36), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "replaced_by_id",
            sa.Integer(),
            sa.ForeignKey("auth_refresh_tokens.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_auth_refresh_tokens_session_id", "auth_refresh_tokens", ["session_id"])
    op.create_index("ix_auth_refresh_tokens_family_id", "auth_refresh_tokens", ["family_id"])
    op.create_index(
        "ix_auth_refresh_tokens_token_hash",
        "auth_refresh_tokens",
        ["token_hash"],
        unique=True,
    )

    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "owner_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("repository_path", sa.Text(), nullable=False),
        sa.Column("repository_name", sa.String(length=255), nullable=True),
        sa.Column("default_branch", sa.String(length=255), nullable=True),
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("owner_id", "repository_path", name="uq_projects_owner_repository"),
    )
    op.create_index("ix_projects_owner_id", "projects", ["owner_id"])

    with op.batch_alter_table("scans") as batch_op:
        batch_op.add_column(
            sa.Column(
                "scan_type",
                sa.String(length=50),
                nullable=False,
                server_default=sa.text("'full'"),
            )
        )
        batch_op.add_column(sa.Column("project_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_scans_project_id_projects",
            "projects",
            ["project_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("ix_scans_project_id", ["project_id"])

    op.create_table(
        "github_integrations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "owner_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("github_user_id", sa.String(length=255), nullable=True),
        sa.Column("github_user_login", sa.String(length=255), nullable=True),
        sa.Column("encrypted_token", sa.Text(), nullable=False),
        sa.Column("scopes", sa.Text(), nullable=True),
        sa.Column(
            "status", sa.String(length=32), nullable=False, server_default=sa.text("'active'")
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("owner_id", "github_user_id", name="uq_github_integrations_owner_user"),
    )
    op.create_index("ix_github_integrations_owner_id", "github_integrations", ["owner_id"])
    op.create_index(
        "ix_github_integrations_github_user_id",
        "github_integrations",
        ["github_user_id"],
    )

    _backfill_legacy_scans()


def _backfill_legacy_scans() -> None:
    """Attach pre-project scans to an inactive legacy owner and local projects.

    The backfill deliberately does not resolve filesystem paths. It groups by
    the stored target string so the migration remains deterministic even when a
    historical path no longer exists on this machine.
    """
    bind = op.get_bind()
    scans = (
        bind.execute(
            sa.text(
                """
            SELECT id, target, target_name, created_at
            FROM scans
            WHERE project_id IS NULL
            ORDER BY created_at, id
            """
            )
        )
        .mappings()
        .all()
    )
    if not scans:
        return

    legacy_id = bind.execute(
        sa.text("SELECT id FROM users WHERE username = 'legacy'")
    ).scalar_one_or_none()
    if legacy_id is None:
        legacy_id = bind.execute(sa.text("SELECT COALESCE(MAX(id), 0) + 1 FROM users")).scalar_one()
        bind.execute(
            sa.text(
                """
                INSERT INTO users
                    (id, username, email, password_hash, is_active, created_at, updated_at)
                VALUES
                    (:id, 'legacy', NULL, '!', :is_active, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """
            ),
            {"id": legacy_id, "is_active": False},
        )

    next_project_id = bind.execute(
        sa.text("SELECT COALESCE(MAX(id), 0) + 1 FROM projects")
    ).scalar_one()
    projects_by_target: dict[str, int] = {}

    for scan in scans:
        target = str(scan["target"] or "").strip()
        target_key = target or f"legacy-target-{scan['id']}"
        project_id = projects_by_target.get(target_key)
        if project_id is None:
            project_id = next_project_id
            next_project_id += 1
            display_name = str(scan["target_name"] or target_key).strip() or target_key
            display_name = display_name[:255]
            bind.execute(
                sa.text(
                    """
                    INSERT INTO projects
                        (id, owner_id, name, source_type, repository_path,
                         repository_name, created_at, updated_at)
                    VALUES
                        (:id, :owner_id, :name, 'local', :repository_path,
                         :repository_name, :created_at, :created_at)
                    """
                ),
                {
                    "id": project_id,
                    "owner_id": legacy_id,
                    "name": display_name,
                    "repository_path": target_key,
                    "repository_name": display_name,
                    "created_at": scan["created_at"],
                },
            )
            projects_by_target[target_key] = project_id

        bind.execute(
            sa.text(
                """
                UPDATE scans
                SET project_id = :project_id, scan_type = 'full'
                WHERE id = :scan_id
                """
            ),
            {"project_id": project_id, "scan_id": scan["id"]},
        )


def downgrade() -> None:
    with op.batch_alter_table("scans") as batch_op:
        batch_op.drop_index("ix_scans_project_id")
        batch_op.drop_constraint("fk_scans_project_id_projects", type_="foreignkey")
        batch_op.drop_column("project_id")
        batch_op.drop_column("scan_type")

    op.drop_table("github_integrations")
    op.drop_table("auth_refresh_tokens")
    op.drop_table("auth_sessions")
    op.drop_table("projects")
    op.drop_table("users")
