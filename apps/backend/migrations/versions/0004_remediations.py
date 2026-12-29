"""Remediation engine: proposed patches, approval and verification.

Revision ID: 0004_remediations
Revises: 0003_scan_lifecycle
Create Date: 2026-12-14
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_remediations"
down_revision = "0003_scan_lifecycle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "remediations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "scan_id",
            sa.String(length=36),
            sa.ForeignKey("scans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("finding_id", sa.Integer(), nullable=True),
        sa.Column("fingerprint", sa.String(length=32), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default=sa.text("'proposed'")
        ),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("impact", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("patch", sa.Text(), nullable=True),
        sa.Column("manual_steps", sa.JSON(), nullable=False),
        sa.Column("files", sa.JSON(), nullable=False),
        sa.Column(
            "generated_by",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'rule-engine'"),
        ),
        sa.Column("workspace_path", sa.Text(), nullable=True),
        sa.Column("verification", sa.JSON(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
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
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("scan_id", "fingerprint", name="uq_remediations_scan_fingerprint"),
    )
    op.create_index("ix_remediations_scan_id", "remediations", ["scan_id"])
    op.create_index("ix_remediations_fingerprint", "remediations", ["fingerprint"])


def downgrade() -> None:
    op.drop_index("ix_remediations_fingerprint", table_name="remediations")
    op.drop_index("ix_remediations_scan_id", table_name="remediations")
    op.drop_table("remediations")
