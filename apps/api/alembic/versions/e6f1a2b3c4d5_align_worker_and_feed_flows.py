"""Align worker tasks and silo level estimates.

Revision ID: e6f1a2b3c4d5
Revises: d5e8f9a2b3c4
Create Date: 2026-07-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e6f1a2b3c4d5"
down_revision: str | None = "d5e8f9a2b3c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "silos",
        sa.Column("layer_count", sa.Integer(), nullable=False, server_default="8"),
    )
    op.add_column("feed_stock_snapshots", sa.Column("level_index", sa.Integer(), nullable=True))
    op.add_column(
        "feed_stock_snapshots",
        sa.Column("fill_percentage", sa.Numeric(5, 2), nullable=True),
    )
    op.add_column(
        "scheduled_activities",
        sa.Column(
            "execution_role",
            sa.String(length=30),
            nullable=False,
            server_default="TECHNICIAN",
        ),
    )
    op.add_column(
        "scheduled_activities",
        sa.Column("all_day", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.execute(
        """
        UPDATE scheduled_activities
        SET execution_role = 'FARM_WORKER'
        WHERE activity_type = 'WEIGHING'
        """
    )


def downgrade() -> None:
    op.drop_column("scheduled_activities", "all_day")
    op.drop_column("scheduled_activities", "execution_role")
    op.drop_column("feed_stock_snapshots", "fill_percentage")
    op.drop_column("feed_stock_snapshots", "level_index")
    op.drop_column("silos", "layer_count")
