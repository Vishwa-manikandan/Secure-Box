"""Scan comparisons, scan metadata and GitHub synchronization state.

Revision ID: 0005_comparisons_github_sync
Revises: 0004_remediations
Create Date: 2026-12-14
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_comparisons_github_sync"
down_revision = "0004_remediations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("projects") as batch_op:
        batch_op.add_column(sa.Column("last_commit_sha", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("last_sync_error", sa.Text(), nullable=True))

    with op.batch_alter_table("scans") as batch_op:
        batch_op.add_column(sa.Column("commit_sha", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("branch", sa.String(length=255), nullable=True))

    op.create_table(
        "scan_comparisons",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "base_scan_id",
            sa.String(length=36),
            sa.ForeignKey("scans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "head_scan_id",
            sa.String(length=36),
            sa.ForeignKey("scans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("counts", sa.JSON(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("base_scan_id", "head_scan_id", name="uq_scan_comparisons_pair"),
    )
    op.create_index("ix_scan_comparisons_base_scan_id", "scan_comparisons", ["base_scan_id"])
    op.create_index("ix_scan_comparisons_head_scan_id", "scan_comparisons", ["head_scan_id"])


def downgrade() -> None:
    op.drop_index("ix_scan_comparisons_head_scan_id", table_name="scan_comparisons")
    op.drop_index("ix_scan_comparisons_base_scan_id", table_name="scan_comparisons")
    op.drop_table("scan_comparisons")

    with op.batch_alter_table("scans") as batch_op:
        batch_op.drop_column("branch")
        batch_op.drop_column("commit_sha")

    with op.batch_alter_table("projects") as batch_op:
        batch_op.drop_column("last_sync_error")
        batch_op.drop_column("last_synced_at")
        batch_op.drop_column("last_commit_sha")
