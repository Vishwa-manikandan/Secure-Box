"""Dismissed findings, package details, email links and import notes.

Revision ID: 0008_product_completion
Revises: 0007_scan_history_index
Create Date: 2026-12-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_product_completion"
down_revision = "0007_scan_history_index"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True)))
    op.add_column("projects", sa.Column("import_note", sa.Text()))
    op.add_column(
        "scans", sa.Column("dismissed_count", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("findings", sa.Column("details", sa.JSON()))
    op.add_column(
        "findings",
        sa.Column("dismissed", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("remediations", sa.Column("title", sa.String(length=200)))
    op.add_column("remediations", sa.Column("severity", sa.String(length=20)))
    op.create_table(
        "account_tokens",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("purpose", sa.String(length=20), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_account_tokens_user_id", "account_tokens", ["user_id"])
    op.create_table(
        "finding_dismissals",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "project_id",
            sa.Integer(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("identity", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "identity", name="uq_finding_dismissals_identity"),
    )
    op.create_index("ix_finding_dismissals_project_id", "finding_dismissals", ["project_id"])


def downgrade() -> None:
    op.drop_table("finding_dismissals")
    op.drop_table("account_tokens")
    with op.batch_alter_table("remediations") as batch_op:
        batch_op.drop_column("severity")
        batch_op.drop_column("title")
    with op.batch_alter_table("findings") as batch_op:
        batch_op.drop_column("dismissed")
        batch_op.drop_column("details")
    with op.batch_alter_table("scans") as batch_op:
        batch_op.drop_column("dismissed_count")
    with op.batch_alter_table("projects") as batch_op:
        batch_op.drop_column("import_note")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("email_verified_at")
