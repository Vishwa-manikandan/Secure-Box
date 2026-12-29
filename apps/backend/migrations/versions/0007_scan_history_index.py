"""Index for each person's newest scans.

Revision ID: 0007_scan_history_index
Revises: 0006_accounts_ownership
Create Date: 2026-12-26
"""

from __future__ import annotations

from alembic import op

revision = "0007_scan_history_index"
down_revision = "0006_accounts_ownership"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_scans_owner_created", "scans", ["owner_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_scans_owner_created", table_name="scans")
