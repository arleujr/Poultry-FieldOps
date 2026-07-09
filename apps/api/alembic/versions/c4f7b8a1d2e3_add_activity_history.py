"""add scheduled activity history

Revision ID: c4f7b8a1d2e3
Revises: abd9d276f0c5
Create Date: 2026-07-09 21:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4f7b8a1d2e3"
down_revision: str | None = "abd9d276f0c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scheduled_activity_history",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=False),
        sa.Column("previous_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("previous_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("new_due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("previous_priority", sa.String(length=20), nullable=True),
        sa.Column("new_priority", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("changed_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["activity_id"], ["scheduled_activities.id"]),
        sa.ForeignKeyConstraint(["changed_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_scheduled_activity_history_activity_id"),
        "scheduled_activity_history",
        ["activity_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_activity_history_changed_by"),
        "scheduled_activity_history",
        ["changed_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_activity_history_organization_id"),
        "scheduled_activity_history",
        ["organization_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_scheduled_activity_history_organization_id"),
        table_name="scheduled_activity_history",
    )
    op.drop_index(
        op.f("ix_scheduled_activity_history_changed_by"),
        table_name="scheduled_activity_history",
    )
    op.drop_index(
        op.f("ix_scheduled_activity_history_activity_id"),
        table_name="scheduled_activity_history",
    )
    op.drop_table("scheduled_activity_history")
