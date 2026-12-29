"""Account names and per-user scan ownership.

Remediation rows are removed: earlier versions stored complete source files in
``remediations.files``, which could include raw credentials. Proposals are
derived data and can be generated again from the stored findings.

Revision ID: 0006_accounts_ownership
Revises: 0005_comparisons_github_sync
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_accounts_ownership"
down_revision = "0005_comparisons_github_sync"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM remediations")

    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("display_name", sa.String(length=120), nullable=True))

    with op.batch_alter_table("scans") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_scans_owner_id_users", "users", ["owner_id"], ["id"], ondelete="CASCADE"
        )
        batch_op.create_index("ix_scans_owner_id", ["owner_id"])

    op.execute(
        "UPDATE scans SET owner_id = "
        "(SELECT projects.owner_id FROM projects WHERE projects.id = scans.project_id) "
        "WHERE project_id IS NOT NULL"
    )


def downgrade() -> None:
    with op.batch_alter_table("scans") as batch_op:
        batch_op.drop_index("ix_scans_owner_id")
        batch_op.drop_constraint("fk_scans_owner_id_users", type_="foreignkey")
        batch_op.drop_column("owner_id")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("display_name")
