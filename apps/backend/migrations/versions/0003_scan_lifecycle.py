"""Scan lifecycle, finding confidence and duplicate-scan locks.

Revision ID: 0003_scan_lifecycle
Revises: 0002_projects_auth_github
Create Date: 2026-12-14
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_scan_lifecycle"
down_revision = "0002_projects_auth_github"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("scans") as batch_op:
        batch_op.add_column(sa.Column("queued_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("error_code", sa.String(length=64), nullable=True))

    with op.batch_alter_table("findings") as batch_op:
        batch_op.add_column(
            sa.Column(
                "confidence",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("80"),
            )
        )
        batch_op.add_column(sa.Column("end_line", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("end_column", sa.Integer(), nullable=True))

    op.create_table(
        "active_scans",
        sa.Column("target_key", sa.String(length=512), primary_key=True),
        sa.Column(
            "scan_id",
            sa.String(length=36),
            sa.ForeignKey("scans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_index("ix_active_scans_scan_id", "active_scans", ["scan_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_active_scans_scan_id", table_name="active_scans")
    op.drop_table("active_scans")

    with op.batch_alter_table("findings") as batch_op:
        batch_op.drop_column("end_column")
        batch_op.drop_column("end_line")
        batch_op.drop_column("confidence")

    with op.batch_alter_table("scans") as batch_op:
        batch_op.drop_column("error_code")
        batch_op.drop_column("cancelled_at")
        batch_op.drop_column("cancel_requested_at")
        batch_op.drop_column("started_at")
        batch_op.drop_column("queued_at")
