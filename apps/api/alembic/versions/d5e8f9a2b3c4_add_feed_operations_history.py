"""add feed operations history and operational indexes

Revision ID: d5e8f9a2b3c4
Revises: c4f7b8a1d2e3
Create Date: 2026-07-09 22:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d5e8f9a2b3c4"
down_revision: str | None = "c4f7b8a1d2e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feed_delivery_status_history",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_id", sa.Uuid(), nullable=False),
        sa.Column("previous_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["delivery_id"], ["feed_deliveries.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feed_delivery_status_history_created_by"),
        "feed_delivery_status_history",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_delivery_status_history_delivery_id"),
        "feed_delivery_status_history",
        ["delivery_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_delivery_status_history_organization_id"),
        "feed_delivery_status_history",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_feed_requests_org_status_date",
        "feed_requests",
        ["organization_id", "status", "desired_delivery_date"],
        unique=False,
    )
    op.create_index(
        "ix_feed_deliveries_org_status_schedule",
        "feed_deliveries",
        ["organization_id", "status", "scheduled_for"],
        unique=False,
    )
    op.create_index(
        "ix_feed_stock_snapshots_org_farm_measured",
        "feed_stock_snapshots",
        ["organization_id", "farm_id", "measured_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_feed_stock_snapshots_org_farm_measured",
        table_name="feed_stock_snapshots",
    )
    op.drop_index(
        "ix_feed_deliveries_org_status_schedule",
        table_name="feed_deliveries",
    )
    op.drop_index(
        "ix_feed_requests_org_status_date",
        table_name="feed_requests",
    )
    op.drop_index(
        op.f("ix_feed_delivery_status_history_organization_id"),
        table_name="feed_delivery_status_history",
    )
    op.drop_index(
        op.f("ix_feed_delivery_status_history_delivery_id"),
        table_name="feed_delivery_status_history",
    )
    op.drop_index(
        op.f("ix_feed_delivery_status_history_created_by"),
        table_name="feed_delivery_status_history",
    )
    op.drop_table("feed_delivery_status_history")
