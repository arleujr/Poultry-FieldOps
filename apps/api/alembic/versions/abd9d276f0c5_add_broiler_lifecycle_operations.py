"""add broiler lifecycle operations

Revision ID: abd9d276f0c5
Revises: 7ff32daa84fa
Create Date: 2026-07-08 23:05:55.585870
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "abd9d276f0c5"
down_revision: str | None = "7ff32daa84fa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "silos",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("poultry_house_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("capacity_kg", sa.Numeric(precision=14, scale=3), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["poultry_house_id"],
            ["poultry_houses.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("farm_id", "name"),
    )
    op.create_index(op.f("ix_silos_farm_id"), "silos", ["farm_id"], unique=False)
    op.create_index(op.f("ix_silos_organization_id"), "silos", ["organization_id"], unique=False)
    op.create_table(
        "feed_stock_snapshots",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=True),
        sa.Column("silo_id", sa.Uuid(), nullable=False),
        sa.Column("feed_type_id", sa.Uuid(), nullable=False),
        sa.Column("quantity_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("measurement_method", sa.String(length=50), nullable=False),
        sa.Column("data_quality", sa.String(length=30), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["feed_type_id"],
            ["feed_types.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["silo_id"],
            ["silos.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feed_stock_snapshots_farm_id"), "feed_stock_snapshots", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_stock_snapshots_feed_type_id"),
        "feed_stock_snapshots",
        ["feed_type_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_stock_snapshots_flock_id"), "feed_stock_snapshots", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_stock_snapshots_measured_at"),
        "feed_stock_snapshots",
        ["measured_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_stock_snapshots_organization_id"),
        "feed_stock_snapshots",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_stock_snapshots_silo_id"), "feed_stock_snapshots", ["silo_id"], unique=False
    )
    op.create_table(
        "flock_closeouts",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("closed_on", sa.Date(), nullable=False),
        sa.Column("final_bird_count", sa.Integer(), nullable=True),
        sa.Column("cumulative_mortality", sa.Integer(), nullable=False),
        sa.Column("cumulative_culls", sa.Integer(), nullable=False),
        sa.Column("mortality_percentage", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("viability_percentage", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("final_average_weight_g", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("accumulated_feed_kg", sa.Numeric(precision=14, scale=3), nullable=True),
        sa.Column("apparent_feed_conversion", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("calculation_profile_code", sa.String(length=80), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("confirmed_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("flock_id"),
    )
    op.create_index(
        op.f("ix_flock_closeouts_flock_id"), "flock_closeouts", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_flock_closeouts_organization_id"),
        "flock_closeouts",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "flock_withdrawals",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("withdrawal_type", sa.String(length=20), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bird_count", sa.Integer(), nullable=False),
        sa.Column("average_weight_g", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("destination", sa.String(length=180), nullable=True),
        sa.Column("document_reference", sa.String(length=160), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_flock_withdrawals_flock_id"), "flock_withdrawals", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_flock_withdrawals_occurred_at"), "flock_withdrawals", ["occurred_at"], unique=False
    )
    op.create_index(
        op.f("ix_flock_withdrawals_organization_id"),
        "flock_withdrawals",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "inter_flock_periods",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("poultry_house_id", sa.Uuid(), nullable=False),
        sa.Column("previous_flock_id", sa.Uuid(), nullable=False),
        sa.Column("started_on", sa.Date(), nullable=False),
        sa.Column("expected_next_placement", sa.Date(), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["poultry_house_id"],
            ["poultry_houses.id"],
        ),
        sa.ForeignKeyConstraint(
            ["previous_flock_id"],
            ["flocks.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_inter_flock_periods_organization_id"),
        "inter_flock_periods",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inter_flock_periods_poultry_house_id"),
        "inter_flock_periods",
        ["poultry_house_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inter_flock_periods_previous_flock_id"),
        "inter_flock_periods",
        ["previous_flock_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inter_flock_periods_status"), "inter_flock_periods", ["status"], unique=False
    )
    op.create_table(
        "scheduled_activities",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=True),
        sa.Column("activity_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("assigned_to", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completion_notes", sa.Text(), nullable=True),
        sa.Column("source_template", sa.String(length=80), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_to"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["teams.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_scheduled_activities_activity_type"),
        "scheduled_activities",
        ["activity_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_activities_assigned_to"),
        "scheduled_activities",
        ["assigned_to"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_activities_due_at"), "scheduled_activities", ["due_at"], unique=False
    )
    op.create_index(
        op.f("ix_scheduled_activities_farm_id"), "scheduled_activities", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_scheduled_activities_flock_id"), "scheduled_activities", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_scheduled_activities_organization_id"),
        "scheduled_activities",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_activities_status"), "scheduled_activities", ["status"], unique=False
    )
    op.create_index(
        op.f("ix_scheduled_activities_team_id"), "scheduled_activities", ["team_id"], unique=False
    )
    op.create_table(
        "feed_requests",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("silo_id", sa.Uuid(), nullable=True),
        sa.Column("feed_type_id", sa.Uuid(), nullable=False),
        sa.Column("requested_quantity_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("current_stock_kg", sa.Numeric(precision=14, scale=3), nullable=True),
        sa.Column("desired_delivery_date", sa.Date(), nullable=False),
        sa.Column("urgency", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("requested_by", sa.Uuid(), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("linked_delivery_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["feed_type_id"],
            ["feed_types.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["linked_delivery_id"],
            ["feed_deliveries.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["requested_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["silo_id"],
            ["silos.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feed_requests_desired_delivery_date"),
        "feed_requests",
        ["desired_delivery_date"],
        unique=False,
    )
    op.create_index(op.f("ix_feed_requests_farm_id"), "feed_requests", ["farm_id"], unique=False)
    op.create_index(
        op.f("ix_feed_requests_feed_type_id"), "feed_requests", ["feed_type_id"], unique=False
    )
    op.create_index(op.f("ix_feed_requests_flock_id"), "feed_requests", ["flock_id"], unique=False)
    op.create_index(
        op.f("ix_feed_requests_organization_id"), "feed_requests", ["organization_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_requests_requested_by"), "feed_requests", ["requested_by"], unique=False
    )
    op.create_index(op.f("ix_feed_requests_status"), "feed_requests", ["status"], unique=False)
    op.create_table(
        "inter_flock_tasks",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("inter_flock_period_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_media_id", sa.Uuid(), nullable=True),
        sa.Column("completion_notes", sa.Text(), nullable=True),
        sa.Column("assigned_to", sa.Uuid(), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assigned_to"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["evidence_media_id"],
            ["media_objects.id"],
        ),
        sa.ForeignKeyConstraint(
            ["inter_flock_period_id"],
            ["inter_flock_periods.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_inter_flock_tasks_inter_flock_period_id"),
        "inter_flock_tasks",
        ["inter_flock_period_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inter_flock_tasks_organization_id"),
        "inter_flock_tasks",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "necropsies",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("visit_id", sa.Uuid(), nullable=True),
        sa.Column("activity_id", sa.Uuid(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bird_age_days", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("birds_evaluated", sa.Integer(), nullable=False),
        sa.Column("technical_conclusion", sa.Text(), nullable=True),
        sa.Column("samples_collected", sa.Text(), nullable=True),
        sa.Column("recommended_follow_up", sa.Text(), nullable=True),
        sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("responsible_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["activity_id"],
            ["scheduled_activities.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["responsible_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["visit_id"],
            ["technical_visits.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_necropsies_farm_id"), "necropsies", ["farm_id"], unique=False)
    op.create_index(op.f("ix_necropsies_flock_id"), "necropsies", ["flock_id"], unique=False)
    op.create_index(op.f("ix_necropsies_occurred_at"), "necropsies", ["occurred_at"], unique=False)
    op.create_index(
        op.f("ix_necropsies_organization_id"), "necropsies", ["organization_id"], unique=False
    )
    op.create_index(
        op.f("ix_necropsies_responsible_user_id"),
        "necropsies",
        ["responsible_user_id"],
        unique=False,
    )
    op.create_table(
        "swab_collections",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=True),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collection_type", sa.String(length=80), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=True),
        sa.Column("laboratory", sa.String(length=160), nullable=True),
        sa.Column("protocol_reference", sa.String(length=160), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("result_reference", sa.String(length=180), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("responsible_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["activity_id"],
            ["scheduled_activities.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["responsible_user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_swab_collections_farm_id"), "swab_collections", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_swab_collections_flock_id"), "swab_collections", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_swab_collections_organization_id"),
        "swab_collections",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_swab_collections_scheduled_for"),
        "swab_collections",
        ["scheduled_for"],
        unique=False,
    )
    op.create_index(
        op.f("ix_swab_collections_status"), "swab_collections", ["status"], unique=False
    )
    op.create_table(
        "technical_diary_entries",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=True),
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("entry_type", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("findings", sa.Text(), nullable=True),
        sa.Column("actions_taken", sa.Text(), nullable=True),
        sa.Column("next_follow_up_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("occurrence_id", sa.Uuid(), nullable=True),
        sa.Column("activity_id", sa.Uuid(), nullable=True),
        sa.Column("visibility", sa.String(length=20), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["activity_id"],
            ["scheduled_activities.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["technician_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_technical_diary_entries_entry_type"),
        "technical_diary_entries",
        ["entry_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technical_diary_entries_farm_id"),
        "technical_diary_entries",
        ["farm_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technical_diary_entries_flock_id"),
        "technical_diary_entries",
        ["flock_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technical_diary_entries_next_follow_up_at"),
        "technical_diary_entries",
        ["next_follow_up_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technical_diary_entries_organization_id"),
        "technical_diary_entries",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technical_diary_entries_technician_id"),
        "technical_diary_entries",
        ["technician_id"],
        unique=False,
    )
    op.create_table(
        "feed_request_status_history",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("feed_request_id", sa.Uuid(), nullable=False),
        sa.Column("previous_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["feed_request_id"],
            ["feed_requests.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feed_request_status_history_feed_request_id"),
        "feed_request_status_history",
        ["feed_request_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_request_status_history_organization_id"),
        "feed_request_status_history",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "medication_records",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("necropsy_id", sa.Uuid(), nullable=True),
        sa.Column("responsible_user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("product", sa.String(length=160), nullable=False),
        sa.Column("dose", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("dose_unit", sa.String(length=30), nullable=True),
        sa.Column("administration_route", sa.String(length=80), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("withdrawal_period_days", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("supporting_document", sa.String(length=500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["flock_id"],
            ["flocks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["necropsy_id"],
            ["necropsies.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["responsible_user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_medication_records_flock_id"), "medication_records", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_medication_records_organization_id"),
        "medication_records",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_medication_records_responsible_user_id"),
        "medication_records",
        ["responsible_user_id"],
        unique=False,
    )
    op.create_table(
        "necropsy_findings",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("necropsy_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["necropsy_id"],
            ["necropsies.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_necropsy_findings_necropsy_id"), "necropsy_findings", ["necropsy_id"], unique=False
    )
    op.create_index(
        op.f("ix_necropsy_findings_organization_id"),
        "necropsy_findings",
        ["organization_id"],
        unique=False,
    )
    with op.batch_alter_table("feed_deliveries") as batch_op:
        batch_op.add_column(sa.Column("flock_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("silo_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("source_reference", sa.String(length=160), nullable=True))
        batch_op.add_column(sa.Column("document_reference", sa.String(length=160), nullable=True))
        batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("received_by", sa.Uuid(), nullable=True))
        batch_op.create_index("ix_feed_deliveries_flock_id", ["flock_id"], unique=False)
        batch_op.create_index("ix_feed_deliveries_silo_id", ["silo_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_feed_deliveries_silo_id_silos", "silos", ["silo_id"], ["id"]
        )
        batch_op.create_foreign_key(
            "fk_feed_deliveries_flock_id_flocks", "flocks", ["flock_id"], ["id"]
        )
        batch_op.create_foreign_key(
            "fk_feed_deliveries_received_by_users", "users", ["received_by"], ["id"]
        )
    op.add_column(
        "flocks",
        sa.Column(
            "production_type", sa.String(length=30), server_default="BROILER", nullable=False
        ),
    )
    op.add_column(
        "flocks", sa.Column("sex", sa.String(length=20), server_default="MIXED", nullable=False)
    )
    op.add_column("flocks", sa.Column("genetic_line", sa.String(length=80), nullable=True))
    op.add_column("flocks", sa.Column("placement_time", sa.Time(), nullable=True))
    op.add_column("flocks", sa.Column("hatch_date", sa.Date(), nullable=True))
    op.add_column("flocks", sa.Column("expected_withdrawal_date", sa.Date(), nullable=True))
    op.add_column("flocks", sa.Column("received_bird_count", sa.Integer(), nullable=True))
    op.add_column(
        "flocks",
        sa.Column("initial_average_weight_g", sa.Numeric(precision=10, scale=2), nullable=True),
    )
    op.add_column(
        "flocks",
        sa.Column("initial_feed_stock_kg", sa.Numeric(precision=14, scale=3), nullable=True),
    )
    op.add_column("flocks", sa.Column("breeder_farm", sa.String(length=160), nullable=True))
    op.add_column("flocks", sa.Column("breeder_flock", sa.String(length=100), nullable=True))
    op.add_column("flocks", sa.Column("hatchery", sa.String(length=160), nullable=True))
    op.add_column("flocks", sa.Column("source_location", sa.String(length=180), nullable=True))
    op.add_column("flocks", sa.Column("transport_reference", sa.String(length=120), nullable=True))
    op.add_column("flocks", sa.Column("driver_name", sa.String(length=160), nullable=True))
    op.add_column("flocks", sa.Column("vehicle_description", sa.String(length=120), nullable=True))
    op.add_column("flocks", sa.Column("vehicle_plate", sa.String(length=20), nullable=True))
    op.add_column(
        "flocks", sa.Column("transport_mortality", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column("flocks", sa.Column("litter_type", sa.String(length=100), nullable=True))
    op.add_column("flocks", sa.Column("litter_condition", sa.String(length=100), nullable=True))
    op.add_column(
        "flocks", sa.Column("schedule_template_code", sa.String(length=80), nullable=True)
    )
    op.add_column(
        "flocks", sa.Column("calculation_profile_code", sa.String(length=80), nullable=True)
    )
    op.add_column("flocks", sa.Column("notes", sa.Text(), nullable=True))
    op.create_index(op.f("ix_flocks_placed_at"), "flocks", ["placed_at"], unique=False)
    with op.batch_alter_table("technical_visits") as batch_op:
        batch_op.add_column(sa.Column("flock_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("reason", sa.String(length=180), nullable=True))
        batch_op.add_column(sa.Column("findings", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("actions_taken", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("next_follow_up_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.create_index("ix_technical_visits_flock_id", ["flock_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_technical_visits_flock_id_flocks", "flocks", ["flock_id"], ["id"]
        )
    with op.batch_alter_table("weight_measurements") as batch_op:
        batch_op.add_column(sa.Column("poultry_house_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("measurement_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("bird_age_days", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("minimum_weight_g", sa.Numeric(precision=10, scale=2), nullable=True)
        )
        batch_op.add_column(
            sa.Column("maximum_weight_g", sa.Numeric(precision=10, scale=2), nullable=True)
        )
        batch_op.add_column(
            sa.Column("male_average_weight_g", sa.Numeric(precision=10, scale=2), nullable=True)
        )
        batch_op.add_column(
            sa.Column("female_average_weight_g", sa.Numeric(precision=10, scale=2), nullable=True)
        )
        batch_op.add_column(
            sa.Column("uniformity_percentage", sa.Numeric(precision=6, scale=2), nullable=True)
        )
        batch_op.add_column(sa.Column("method", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("source", sa.String(length=20), server_default="APP", nullable=False)
        )
        batch_op.add_column(
            sa.Column(
                "confirmation_status",
                sa.String(length=20),
                server_default="CONFIRMED",
                nullable=False,
            )
        )
        batch_op.create_index(
            "ix_weight_measurements_measurement_date", ["measurement_date"], unique=False
        )
        batch_op.create_foreign_key(
            "fk_weight_measurements_poultry_house_id_poultry_houses",
            "poultry_houses",
            ["poultry_house_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("weight_measurements") as batch_op:
        batch_op.drop_constraint(
            "fk_weight_measurements_poultry_house_id_poultry_houses", type_="foreignkey"
        )
        batch_op.drop_index("ix_weight_measurements_measurement_date")
        for column_name in (
            "confirmation_status",
            "source",
            "notes",
            "method",
            "uniformity_percentage",
            "female_average_weight_g",
            "male_average_weight_g",
            "maximum_weight_g",
            "minimum_weight_g",
            "bird_age_days",
            "measurement_date",
            "poultry_house_id",
        ):
            batch_op.drop_column(column_name)

    with op.batch_alter_table("technical_visits") as batch_op:
        batch_op.drop_constraint("fk_technical_visits_flock_id_flocks", type_="foreignkey")
        batch_op.drop_index("ix_technical_visits_flock_id")
        for column_name in (
            "next_follow_up_at",
            "actions_taken",
            "findings",
            "reason",
            "completed_at",
            "started_at",
            "flock_id",
        ):
            batch_op.drop_column(column_name)

    op.drop_index(op.f("ix_flocks_placed_at"), table_name="flocks")
    for column_name in (
        "notes",
        "calculation_profile_code",
        "schedule_template_code",
        "litter_condition",
        "litter_type",
        "transport_mortality",
        "vehicle_plate",
        "vehicle_description",
        "driver_name",
        "transport_reference",
        "source_location",
        "hatchery",
        "breeder_flock",
        "breeder_farm",
        "initial_feed_stock_kg",
        "initial_average_weight_g",
        "received_bird_count",
        "expected_withdrawal_date",
        "hatch_date",
        "placement_time",
        "genetic_line",
        "sex",
        "production_type",
    ):
        op.drop_column("flocks", column_name)

    with op.batch_alter_table("feed_deliveries") as batch_op:
        batch_op.drop_constraint("fk_feed_deliveries_received_by_users", type_="foreignkey")
        batch_op.drop_constraint("fk_feed_deliveries_flock_id_flocks", type_="foreignkey")
        batch_op.drop_constraint("fk_feed_deliveries_silo_id_silos", type_="foreignkey")
        batch_op.drop_index("ix_feed_deliveries_silo_id")
        batch_op.drop_index("ix_feed_deliveries_flock_id")
        for column_name in (
            "received_by",
            "notes",
            "document_reference",
            "source_reference",
            "silo_id",
            "flock_id",
        ):
            batch_op.drop_column(column_name)
    op.drop_index(op.f("ix_necropsy_findings_organization_id"), table_name="necropsy_findings")
    op.drop_index(op.f("ix_necropsy_findings_necropsy_id"), table_name="necropsy_findings")
    op.drop_table("necropsy_findings")
    op.drop_index(
        op.f("ix_medication_records_responsible_user_id"), table_name="medication_records"
    )
    op.drop_index(op.f("ix_medication_records_organization_id"), table_name="medication_records")
    op.drop_index(op.f("ix_medication_records_flock_id"), table_name="medication_records")
    op.drop_table("medication_records")
    op.drop_index(
        op.f("ix_feed_request_status_history_organization_id"),
        table_name="feed_request_status_history",
    )
    op.drop_index(
        op.f("ix_feed_request_status_history_feed_request_id"),
        table_name="feed_request_status_history",
    )
    op.drop_table("feed_request_status_history")
    op.drop_index(
        op.f("ix_technical_diary_entries_technician_id"), table_name="technical_diary_entries"
    )
    op.drop_index(
        op.f("ix_technical_diary_entries_organization_id"), table_name="technical_diary_entries"
    )
    op.drop_index(
        op.f("ix_technical_diary_entries_next_follow_up_at"), table_name="technical_diary_entries"
    )
    op.drop_index(op.f("ix_technical_diary_entries_flock_id"), table_name="technical_diary_entries")
    op.drop_index(op.f("ix_technical_diary_entries_farm_id"), table_name="technical_diary_entries")
    op.drop_index(
        op.f("ix_technical_diary_entries_entry_type"), table_name="technical_diary_entries"
    )
    op.drop_table("technical_diary_entries")
    op.drop_index(op.f("ix_swab_collections_status"), table_name="swab_collections")
    op.drop_index(op.f("ix_swab_collections_scheduled_for"), table_name="swab_collections")
    op.drop_index(op.f("ix_swab_collections_organization_id"), table_name="swab_collections")
    op.drop_index(op.f("ix_swab_collections_flock_id"), table_name="swab_collections")
    op.drop_index(op.f("ix_swab_collections_farm_id"), table_name="swab_collections")
    op.drop_table("swab_collections")
    op.drop_index(op.f("ix_necropsies_responsible_user_id"), table_name="necropsies")
    op.drop_index(op.f("ix_necropsies_organization_id"), table_name="necropsies")
    op.drop_index(op.f("ix_necropsies_occurred_at"), table_name="necropsies")
    op.drop_index(op.f("ix_necropsies_flock_id"), table_name="necropsies")
    op.drop_index(op.f("ix_necropsies_farm_id"), table_name="necropsies")
    op.drop_table("necropsies")
    op.drop_index(op.f("ix_inter_flock_tasks_organization_id"), table_name="inter_flock_tasks")
    op.drop_index(
        op.f("ix_inter_flock_tasks_inter_flock_period_id"), table_name="inter_flock_tasks"
    )
    op.drop_table("inter_flock_tasks")
    op.drop_index(op.f("ix_feed_requests_status"), table_name="feed_requests")
    op.drop_index(op.f("ix_feed_requests_requested_by"), table_name="feed_requests")
    op.drop_index(op.f("ix_feed_requests_organization_id"), table_name="feed_requests")
    op.drop_index(op.f("ix_feed_requests_flock_id"), table_name="feed_requests")
    op.drop_index(op.f("ix_feed_requests_feed_type_id"), table_name="feed_requests")
    op.drop_index(op.f("ix_feed_requests_farm_id"), table_name="feed_requests")
    op.drop_index(op.f("ix_feed_requests_desired_delivery_date"), table_name="feed_requests")
    op.drop_table("feed_requests")
    op.drop_index(op.f("ix_scheduled_activities_team_id"), table_name="scheduled_activities")
    op.drop_index(op.f("ix_scheduled_activities_status"), table_name="scheduled_activities")
    op.drop_index(
        op.f("ix_scheduled_activities_organization_id"), table_name="scheduled_activities"
    )
    op.drop_index(op.f("ix_scheduled_activities_flock_id"), table_name="scheduled_activities")
    op.drop_index(op.f("ix_scheduled_activities_farm_id"), table_name="scheduled_activities")
    op.drop_index(op.f("ix_scheduled_activities_due_at"), table_name="scheduled_activities")
    op.drop_index(op.f("ix_scheduled_activities_assigned_to"), table_name="scheduled_activities")
    op.drop_index(op.f("ix_scheduled_activities_activity_type"), table_name="scheduled_activities")
    op.drop_table("scheduled_activities")
    op.drop_index(op.f("ix_inter_flock_periods_status"), table_name="inter_flock_periods")
    op.drop_index(
        op.f("ix_inter_flock_periods_previous_flock_id"), table_name="inter_flock_periods"
    )
    op.drop_index(op.f("ix_inter_flock_periods_poultry_house_id"), table_name="inter_flock_periods")
    op.drop_index(op.f("ix_inter_flock_periods_organization_id"), table_name="inter_flock_periods")
    op.drop_table("inter_flock_periods")
    op.drop_index(op.f("ix_flock_withdrawals_organization_id"), table_name="flock_withdrawals")
    op.drop_index(op.f("ix_flock_withdrawals_occurred_at"), table_name="flock_withdrawals")
    op.drop_index(op.f("ix_flock_withdrawals_flock_id"), table_name="flock_withdrawals")
    op.drop_table("flock_withdrawals")
    op.drop_index(op.f("ix_flock_closeouts_organization_id"), table_name="flock_closeouts")
    op.drop_index(op.f("ix_flock_closeouts_flock_id"), table_name="flock_closeouts")
    op.drop_table("flock_closeouts")
    op.drop_index(op.f("ix_feed_stock_snapshots_silo_id"), table_name="feed_stock_snapshots")
    op.drop_index(
        op.f("ix_feed_stock_snapshots_organization_id"), table_name="feed_stock_snapshots"
    )
    op.drop_index(op.f("ix_feed_stock_snapshots_measured_at"), table_name="feed_stock_snapshots")
    op.drop_index(op.f("ix_feed_stock_snapshots_flock_id"), table_name="feed_stock_snapshots")
    op.drop_index(op.f("ix_feed_stock_snapshots_feed_type_id"), table_name="feed_stock_snapshots")
    op.drop_index(op.f("ix_feed_stock_snapshots_farm_id"), table_name="feed_stock_snapshots")
    op.drop_table("feed_stock_snapshots")
    op.drop_index(op.f("ix_silos_organization_id"), table_name="silos")
    op.drop_index(op.f("ix_silos_farm_id"), table_name="silos")
    op.drop_table("silos")
