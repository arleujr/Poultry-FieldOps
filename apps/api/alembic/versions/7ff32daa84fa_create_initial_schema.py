"""create initial schema

Revision ID: 7ff32daa84fa
Revises:
Create Date: 2026-07-08 17:42:33.164923
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7ff32daa84fa"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "roles",
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("permissions", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "outbound_messages",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("provider_message_id", sa.String(length=160), nullable=True),
        sa.Column("recipient_phone", sa.String(length=32), nullable=False),
        sa.Column("message_type", sa.String(length=30), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("delivery_status", sa.String(length=30), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("correlation_id", sa.String(length=100), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_outbound_messages_correlation_id"),
        "outbound_messages",
        ["correlation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_outbound_messages_organization_id"),
        "outbound_messages",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_outbound_messages_provider_message_id"),
        "outbound_messages",
        ["provider_message_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_outbound_messages_recipient_phone"),
        "outbound_messages",
        ["recipient_phone"],
        unique=False,
    )
    op.create_table(
        "outbox_events",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("aggregate_type", sa.String(length=80), nullable=False),
        sa.Column("aggregate_id", sa.Uuid(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.String(length=120), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("correlation_id", sa.String(length=100), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key"),
    )
    op.create_index(
        op.f("ix_outbox_events_aggregate_id"), "outbox_events", ["aggregate_id"], unique=False
    )
    op.create_index(
        op.f("ix_outbox_events_available_at"), "outbox_events", ["available_at"], unique=False
    )
    op.create_index(
        op.f("ix_outbox_events_correlation_id"), "outbox_events", ["correlation_id"], unique=False
    )
    op.create_index(
        op.f("ix_outbox_events_event_type"), "outbox_events", ["event_type"], unique=False
    )
    op.create_index(
        op.f("ix_outbox_events_idempotency_key"), "outbox_events", ["idempotency_key"], unique=False
    )
    op.create_index(
        op.f("ix_outbox_events_organization_id"), "outbox_events", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_outbox_events_status"), "outbox_events", ["status"], unique=False)
    op.create_table(
        "teams",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "name"),
    )
    op.create_index(op.f("ix_teams_organization_id"), "teams", ["organization_id"], unique=False)
    op.create_table(
        "users",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=True),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("locale", sa.String(length=10), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("token_version", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["teams.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "email"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=False)
    op.create_index(op.f("ix_users_organization_id"), "users", ["organization_id"], unique=False)
    op.create_index(op.f("ix_users_phone"), "users", ["phone"], unique=False)
    op.create_index(op.f("ix_users_team_id"), "users", ["team_id"], unique=False)
    op.create_table(
        "alert_rules",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("metric", sa.String(length=80), nullable=False),
        sa.Column("operator", sa.String(length=20), nullable=False),
        sa.Column("threshold", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("threshold_unit", sa.String(length=30), nullable=False),
        sa.Column("time_window", sa.String(length=40), nullable=True),
        sa.Column("comparison_period", sa.String(length=40), nullable=True),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("target_roles", sa.JSON(), nullable=False),
        sa.Column("jurisdiction", sa.String(length=30), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("rule_version", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("regulatory_flag", sa.Boolean(), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", "rule_version"),
    )
    op.create_index(op.f("ix_alert_rules_category"), "alert_rules", ["category"], unique=False)
    op.create_index(op.f("ix_alert_rules_code"), "alert_rules", ["code"], unique=False)
    op.create_index(op.f("ix_alert_rules_enabled"), "alert_rules", ["enabled"], unique=False)
    op.create_index(
        op.f("ix_alert_rules_organization_id"), "alert_rules", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_alert_rules_severity"), "alert_rules", ["severity"], unique=False)
    op.create_table(
        "audit_logs",
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("before", sa.JSON(), nullable=True),
        sa.Column("after", sa.JSON(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("correlation_id", sa.String(length=100), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_logs_action"), "audit_logs", ["action"], unique=False)
    op.create_index(
        op.f("ix_audit_logs_actor_user_id"), "audit_logs", ["actor_user_id"], unique=False
    )
    op.create_index(
        op.f("ix_audit_logs_correlation_id"), "audit_logs", ["correlation_id"], unique=False
    )
    op.create_index(op.f("ix_audit_logs_created_at"), "audit_logs", ["created_at"], unique=False)
    op.create_index(op.f("ix_audit_logs_entity_id"), "audit_logs", ["entity_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_entity_type"), "audit_logs", ["entity_type"], unique=False)
    op.create_index(
        op.f("ix_audit_logs_organization_id"), "audit_logs", ["organization_id"], unique=False
    )
    op.create_table(
        "conversations",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("external_reference", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_conversations_expires_at"), "conversations", ["expires_at"], unique=False
    )
    op.create_index(
        op.f("ix_conversations_external_reference"),
        "conversations",
        ["external_reference"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversations_organization_id"), "conversations", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_conversations_user_id"), "conversations", ["user_id"], unique=False)
    op.create_table(
        "farms",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=2), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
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
            ["team_id"],
            ["teams.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "name"),
    )
    op.create_index(op.f("ix_farms_organization_id"), "farms", ["organization_id"], unique=False)
    op.create_index(op.f("ix_farms_team_id"), "farms", ["team_id"], unique=False)
    op.create_table(
        "feed_types",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("unit", sa.String(length=20), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "name"),
    )
    op.create_index(
        op.f("ix_feed_types_organization_id"), "feed_types", ["organization_id"], unique=False
    )
    op.create_table(
        "feeding_programs",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("source", sa.String(length=180), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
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
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feeding_programs_organization_id"),
        "feeding_programs",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "media_objects",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("thumbnail_key", sa.String(length=500), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("media_kind", sa.String(length=20), nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index(
        op.f("ix_media_objects_organization_id"), "media_objects", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_media_objects_sha256"), "media_objects", ["sha256"], unique=False)
    op.create_table(
        "message_extractions",
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.String(length=60), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("prompt_version", sa.String(length=30), nullable=False),
        sa.Column("schema_version", sa.String(length=30), nullable=False),
        sa.Column("confidence", sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column("raw_input", sa.Text(), nullable=False),
        sa.Column("raw_output", sa.Text(), nullable=True),
        sa.Column("validated_output", sa.JSON(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("confirmed_by", sa.Uuid(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_message_extractions_organization_id"),
        "message_extractions",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "notification_preferences",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("channels", sa.JSON(), nullable=False),
        sa.Column("quiet_hours", sa.JSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "category"),
    )
    op.create_index(
        op.f("ix_notification_preferences_organization_id"),
        "notification_preferences",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notification_preferences_user_id"),
        "notification_preferences",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "operational_digests",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("target_user_id", sa.Uuid(), nullable=False),
        sa.Column("digest_type", sa.String(length=30), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["target_user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_operational_digests_organization_id"),
        "operational_digests",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_digests_target_user_id"),
        "operational_digests",
        ["target_user_id"],
        unique=False,
    )
    op.create_table(
        "push_subscriptions",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False),
        sa.Column("endpoint_hash", sa.String(length=64), nullable=False),
        sa.Column("p256dh", sa.Text(), nullable=False),
        sa.Column("auth", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "endpoint_hash"),
    )
    op.create_index(
        op.f("ix_push_subscriptions_organization_id"),
        "push_subscriptions",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_push_subscriptions_user_id"), "push_subscriptions", ["user_id"], unique=False
    )
    op.create_table(
        "refresh_tokens",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        op.f("ix_refresh_tokens_expires_at"), "refresh_tokens", ["expires_at"], unique=False
    )
    op.create_index(
        op.f("ix_refresh_tokens_organization_id"),
        "refresh_tokens",
        ["organization_id"],
        unique=False,
    )
    op.create_index(op.f("ix_refresh_tokens_user_id"), "refresh_tokens", ["user_id"], unique=False)
    op.create_table(
        "user_roles",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "role_id"),
    )
    op.create_index(
        op.f("ix_user_roles_organization_id"), "user_roles", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_user_roles_role_id"), "user_roles", ["role_id"], unique=False)
    op.create_index(op.f("ix_user_roles_user_id"), "user_roles", ["user_id"], unique=False)
    op.create_table(
        "conversation_states",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("state", sa.String(length=40), nullable=False),
        sa.Column("context", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_conversation_states_conversation_id"),
        "conversation_states",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversation_states_expires_at"),
        "conversation_states",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversation_states_organization_id"),
        "conversation_states",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversation_states_state"), "conversation_states", ["state"], unique=False
    )
    op.create_table(
        "feed_deliveries",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("feed_type_id", sa.Uuid(), nullable=False),
        sa.Column("quantity_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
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
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["feed_type_id"],
            ["feed_types.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feed_deliveries_farm_id"), "feed_deliveries", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_deliveries_feed_type_id"), "feed_deliveries", ["feed_type_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_deliveries_organization_id"),
        "feed_deliveries",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_deliveries_scheduled_for"), "feed_deliveries", ["scheduled_for"], unique=False
    )
    op.create_table(
        "feed_inventories",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("feed_type_id", sa.Uuid(), nullable=False),
        sa.Column("available_stock_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("safety_stock_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("last_counted_at", sa.DateTime(timezone=True), nullable=False),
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
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "farm_id", "feed_type_id"),
    )
    op.create_index(
        op.f("ix_feed_inventories_farm_id"), "feed_inventories", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_inventories_feed_type_id"), "feed_inventories", ["feed_type_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_inventories_organization_id"),
        "feed_inventories",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "feeding_phases",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("feeding_program_id", sa.Uuid(), nullable=False),
        sa.Column("feed_type_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("start_age_days", sa.Integer(), nullable=False),
        sa.Column("end_age_days", sa.Integer(), nullable=False),
        sa.Column(
            "expected_daily_consumption_per_bird_kg",
            sa.Numeric(precision=10, scale=6),
            nullable=False,
        ),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["feed_type_id"],
            ["feed_types.id"],
        ),
        sa.ForeignKeyConstraint(
            ["feeding_program_id"],
            ["feeding_programs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("feeding_program_id", "start_age_days", "end_age_days"),
    )
    op.create_index(
        op.f("ix_feeding_phases_feed_type_id"), "feeding_phases", ["feed_type_id"], unique=False
    )
    op.create_index(
        op.f("ix_feeding_phases_feeding_program_id"),
        "feeding_phases",
        ["feeding_program_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feeding_phases_organization_id"),
        "feeding_phases",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "inbound_messages",
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("provider_message_id", sa.String(length=160), nullable=False),
        sa.Column("sender_phone", sa.String(length=32), nullable=False),
        sa.Column("recipient_phone", sa.String(length=32), nullable=True),
        sa.Column("provider_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("message_type", sa.String(length=30), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("normalized_content", sa.JSON(), nullable=False),
        sa.Column("media_reference", sa.String(length=500), nullable=True),
        sa.Column("processing_status", sa.String(length=30), nullable=False),
        sa.Column("delivery_status", sa.String(length=30), nullable=True),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("extraction_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["extraction_id"],
            ["message_extractions.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_message_id"),
    )
    op.create_index(
        op.f("ix_inbound_messages_organization_id"),
        "inbound_messages",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inbound_messages_payload_hash"), "inbound_messages", ["payload_hash"], unique=False
    )
    op.create_index(
        op.f("ix_inbound_messages_processing_status"),
        "inbound_messages",
        ["processing_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inbound_messages_provider_message_id"),
        "inbound_messages",
        ["provider_message_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inbound_messages_sender_phone"), "inbound_messages", ["sender_phone"], unique=False
    )
    op.create_index(
        op.f("ix_inbound_messages_user_id"), "inbound_messages", ["user_id"], unique=False
    )
    op.create_table(
        "poultry_houses",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("farm_id", "name"),
    )
    op.create_index(op.f("ix_poultry_houses_farm_id"), "poultry_houses", ["farm_id"], unique=False)
    op.create_index(
        op.f("ix_poultry_houses_organization_id"),
        "poultry_houses",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "technical_visits",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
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
            ["farm_id"],
            ["farms.id"],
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
        op.f("ix_technical_visits_farm_id"), "technical_visits", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_technical_visits_organization_id"),
        "technical_visits",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technical_visits_scheduled_for"),
        "technical_visits",
        ["scheduled_for"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technical_visits_technician_id"),
        "technical_visits",
        ["technician_id"],
        unique=False,
    )
    op.create_table(
        "technician_farm_assignments",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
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
        sa.UniqueConstraint("technician_id", "farm_id"),
    )
    op.create_index(
        op.f("ix_technician_farm_assignments_farm_id"),
        "technician_farm_assignments",
        ["farm_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technician_farm_assignments_organization_id"),
        "technician_farm_assignments",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technician_farm_assignments_technician_id"),
        "technician_farm_assignments",
        ["technician_id"],
        unique=False,
    )
    op.create_table(
        "user_farm_assignments",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("scope", sa.String(length=30), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["farm_id"],
            ["farms.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "farm_id"),
    )
    op.create_index(
        op.f("ix_user_farm_assignments_farm_id"), "user_farm_assignments", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_user_farm_assignments_organization_id"),
        "user_farm_assignments",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_user_farm_assignments_user_id"), "user_farm_assignments", ["user_id"], unique=False
    )
    op.create_table(
        "feed_inventory_movements",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("inventory_id", sa.Uuid(), nullable=False),
        sa.Column("movement_type", sa.String(length=30), nullable=False),
        sa.Column("quantity_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reference_type", sa.String(length=40), nullable=True),
        sa.Column("reference_id", sa.Uuid(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["inventory_id"],
            ["feed_inventories.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key"),
    )
    op.create_index(
        op.f("ix_feed_inventory_movements_inventory_id"),
        "feed_inventory_movements",
        ["inventory_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_inventory_movements_organization_id"),
        "feed_inventory_movements",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_inventory_movements_reference_id"),
        "feed_inventory_movements",
        ["reference_id"],
        unique=False,
    )
    op.create_table(
        "flocks",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("poultry_house_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("placed_at", sa.Date(), nullable=False),
        sa.Column("initial_bird_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("closed_at", sa.Date(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code"),
    )
    op.create_index(op.f("ix_flocks_organization_id"), "flocks", ["organization_id"], unique=False)
    op.create_index(
        op.f("ix_flocks_poultry_house_id"), "flocks", ["poultry_house_id"], unique=False
    )
    op.create_index(op.f("ix_flocks_status"), "flocks", ["status"], unique=False)
    op.create_table(
        "alerts",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=True),
        sa.Column("farm_id", sa.Uuid(), nullable=True),
        sa.Column("poultry_house_id", sa.Uuid(), nullable=True),
        sa.Column("flock_id", sa.Uuid(), nullable=True),
        sa.Column("rule_id", sa.Uuid(), nullable=True),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("deduplication_key", sa.String(length=200), nullable=False),
        sa.Column("requires_acknowledgement", sa.Boolean(), nullable=False),
        sa.Column("acknowledged_by", sa.Uuid(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["acknowledged_by"],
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
            ["poultry_house_id"],
            ["poultry_houses.id"],
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["rule_id"],
            ["alert_rules.id"],
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["teams.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "deduplication_key"),
    )
    op.create_index(op.f("ix_alerts_category"), "alerts", ["category"], unique=False)
    op.create_index(
        op.f("ix_alerts_deduplication_key"), "alerts", ["deduplication_key"], unique=False
    )
    op.create_index(op.f("ix_alerts_farm_id"), "alerts", ["farm_id"], unique=False)
    op.create_index(op.f("ix_alerts_flock_id"), "alerts", ["flock_id"], unique=False)
    op.create_index(op.f("ix_alerts_organization_id"), "alerts", ["organization_id"], unique=False)
    op.create_index(op.f("ix_alerts_rule_id"), "alerts", ["rule_id"], unique=False)
    op.create_index(op.f("ix_alerts_severity"), "alerts", ["severity"], unique=False)
    op.create_index(op.f("ix_alerts_status"), "alerts", ["status"], unique=False)
    op.create_index(op.f("ix_alerts_team_id"), "alerts", ["team_id"], unique=False)
    op.create_table(
        "daily_records",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("poultry_house_id", sa.Uuid(), nullable=False),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("bird_age_days", sa.Integer(), nullable=False),
        sa.Column("mortality_count", sa.Integer(), nullable=True),
        sa.Column("cull_count", sa.Integer(), nullable=True),
        sa.Column("estimated_live_birds", sa.Integer(), nullable=True),
        sa.Column("feed_consumption_kg", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("water_consumption_l", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("feed_stock_kg", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("min_temperature_c", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("max_temperature_c", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("average_temperature_c", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("average_weight_g", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("observations", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("confirmation_status", sa.String(length=20), nullable=False),
        sa.Column("client_generated_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("confirmed_by", sa.Uuid(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data_quality", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["users.id"],
        ),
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
        sa.ForeignKeyConstraint(
            ["poultry_house_id"],
            ["poultry_houses.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "client_generated_id"),
        sa.UniqueConstraint("organization_id", "idempotency_key"),
    )
    op.create_index(
        op.f("ix_daily_records_client_generated_id"),
        "daily_records",
        ["client_generated_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_daily_records_confirmation_status"),
        "daily_records",
        ["confirmation_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_daily_records_created_by"), "daily_records", ["created_by"], unique=False
    )
    op.create_index(op.f("ix_daily_records_flock_id"), "daily_records", ["flock_id"], unique=False)
    op.create_index(
        op.f("ix_daily_records_idempotency_key"), "daily_records", ["idempotency_key"], unique=False
    )
    op.create_index(
        op.f("ix_daily_records_organization_id"), "daily_records", ["organization_id"], unique=False
    )
    op.create_index(
        op.f("ix_daily_records_poultry_house_id"),
        "daily_records",
        ["poultry_house_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_daily_records_record_date"), "daily_records", ["record_date"], unique=False
    )
    op.create_index(op.f("ix_daily_records_source"), "daily_records", ["source"], unique=False)
    op.create_index(
        "uq_daily_records_confirmed",
        "daily_records",
        ["organization_id", "flock_id", "poultry_house_id", "record_date"],
        unique=True,
        postgresql_where=sa.text("confirmation_status = 'CONFIRMED'"),
        sqlite_where=sa.text("confirmation_status = 'CONFIRMED'"),
    )
    op.create_table(
        "feed_demand_forecasts",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("feed_type_id", sa.Uuid(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("estimated_live_birds", sa.Integer(), nullable=False),
        sa.Column(
            "expected_daily_consumption_per_bird_kg",
            sa.Numeric(precision=10, scale=6),
            nullable=False,
        ),
        sa.Column("projected_requirement_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("available_stock_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("projected_shortage_kg", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feed_demand_forecasts_farm_id"), "feed_demand_forecasts", ["farm_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_demand_forecasts_feed_type_id"),
        "feed_demand_forecasts",
        ["feed_type_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_demand_forecasts_flock_id"),
        "feed_demand_forecasts",
        ["flock_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_demand_forecasts_organization_id"),
        "feed_demand_forecasts",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "notifications",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=True),
        sa.Column("farm_id", sa.Uuid(), nullable=True),
        sa.Column("poultry_house_id", sa.Uuid(), nullable=True),
        sa.Column("flock_id", sa.Uuid(), nullable=True),
        sa.Column("source_user_id", sa.Uuid(), nullable=True),
        sa.Column("target_user_id", sa.Uuid(), nullable=True),
        sa.Column("target_role", sa.String(length=50), nullable=True),
        sa.Column("type", sa.String(length=50), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("channels", sa.JSON(), nullable=False),
        sa.Column("delivery_status", sa.JSON(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("action_url", sa.String(length=500), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("deduplication_key", sa.String(length=200), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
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
            ["poultry_house_id"],
            ["poultry_houses.id"],
        ),
        sa.ForeignKeyConstraint(
            ["source_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["target_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["teams.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "deduplication_key", "target_user_id"),
    )
    op.create_index(op.f("ix_notifications_category"), "notifications", ["category"], unique=False)
    op.create_index(
        op.f("ix_notifications_deduplication_key"),
        "notifications",
        ["deduplication_key"],
        unique=False,
    )
    op.create_index(op.f("ix_notifications_farm_id"), "notifications", ["farm_id"], unique=False)
    op.create_index(op.f("ix_notifications_flock_id"), "notifications", ["flock_id"], unique=False)
    op.create_index(
        op.f("ix_notifications_organization_id"), "notifications", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_notifications_severity"), "notifications", ["severity"], unique=False)
    op.create_index(
        op.f("ix_notifications_target_role"), "notifications", ["target_role"], unique=False
    )
    op.create_index(
        op.f("ix_notifications_target_user_id"), "notifications", ["target_user_id"], unique=False
    )
    op.create_index(op.f("ix_notifications_team_id"), "notifications", ["team_id"], unique=False)
    op.create_table(
        "occurrences",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("poultry_house_id", sa.Uuid(), nullable=True),
        sa.Column("flock_id", sa.Uuid(), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("perceived_urgency", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("assigned_to", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["poultry_house_id"],
            ["poultry_houses.id"],
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["teams.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_occurrences_assigned_to"), "occurrences", ["assigned_to"], unique=False
    )
    op.create_index(op.f("ix_occurrences_category"), "occurrences", ["category"], unique=False)
    op.create_index(op.f("ix_occurrences_created_by"), "occurrences", ["created_by"], unique=False)
    op.create_index(op.f("ix_occurrences_farm_id"), "occurrences", ["farm_id"], unique=False)
    op.create_index(
        op.f("ix_occurrences_organization_id"), "occurrences", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_occurrences_status"), "occurrences", ["status"], unique=False)
    op.create_index(op.f("ix_occurrences_team_id"), "occurrences", ["team_id"], unique=False)
    op.create_table(
        "action_plans",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("occurrence_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("responsible_id", sa.Uuid(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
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
            ["occurrence_id"],
            ["occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["responsible_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_action_plans_occurrence_id"), "action_plans", ["occurrence_id"], unique=False
    )
    op.create_index(
        op.f("ix_action_plans_organization_id"), "action_plans", ["organization_id"], unique=False
    )
    op.create_index(
        op.f("ix_action_plans_responsible_id"), "action_plans", ["responsible_id"], unique=False
    )
    op.create_table(
        "alert_events",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("alert_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["alert_id"],
            ["alerts.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_alert_events_alert_id"), "alert_events", ["alert_id"], unique=False)
    op.create_index(
        op.f("ix_alert_events_organization_id"), "alert_events", ["organization_id"], unique=False
    )
    op.create_table(
        "cull_records",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("daily_record_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["daily_record_id"],
            ["daily_records.id"],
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
        op.f("ix_cull_records_daily_record_id"), "cull_records", ["daily_record_id"], unique=False
    )
    op.create_index(op.f("ix_cull_records_flock_id"), "cull_records", ["flock_id"], unique=False)
    op.create_index(
        op.f("ix_cull_records_organization_id"), "cull_records", ["organization_id"], unique=False
    )
    op.create_table(
        "daily_record_revisions",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("daily_record_id", sa.Uuid(), nullable=False),
        sa.Column("field_name", sa.String(length=80), nullable=False),
        sa.Column("previous_value", sa.JSON(), nullable=True),
        sa.Column("new_value", sa.JSON(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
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
            ["daily_record_id"],
            ["daily_records.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_daily_record_revisions_created_by"),
        "daily_record_revisions",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_daily_record_revisions_daily_record_id"),
        "daily_record_revisions",
        ["daily_record_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_daily_record_revisions_organization_id"),
        "daily_record_revisions",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "feed_alerts",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("farm_id", sa.Uuid(), nullable=False),
        sa.Column("feed_type_id", sa.Uuid(), nullable=False),
        sa.Column("alert_id", sa.Uuid(), nullable=False),
        sa.Column("forecast_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["alert_id"],
            ["alerts.id"],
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
            ["forecast_id"],
            ["feed_demand_forecasts.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_feed_alerts_alert_id"), "feed_alerts", ["alert_id"], unique=False)
    op.create_index(op.f("ix_feed_alerts_farm_id"), "feed_alerts", ["farm_id"], unique=False)
    op.create_index(
        op.f("ix_feed_alerts_feed_type_id"), "feed_alerts", ["feed_type_id"], unique=False
    )
    op.create_index(
        op.f("ix_feed_alerts_organization_id"), "feed_alerts", ["organization_id"], unique=False
    )
    op.create_table(
        "feed_consumption_records",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("daily_record_id", sa.Uuid(), nullable=True),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("feed_type_id", sa.Uuid(), nullable=True),
        sa.Column("quantity_kg", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["daily_record_id"],
            ["daily_records.id"],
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
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feed_consumption_records_daily_record_id"),
        "feed_consumption_records",
        ["daily_record_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_consumption_records_flock_id"),
        "feed_consumption_records",
        ["flock_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_consumption_records_organization_id"),
        "feed_consumption_records",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feed_consumption_records_record_date"),
        "feed_consumption_records",
        ["record_date"],
        unique=False,
    )
    op.create_table(
        "mortality_records",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("daily_record_id", sa.Uuid(), nullable=False),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["daily_record_id"],
            ["daily_records.id"],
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
        op.f("ix_mortality_records_daily_record_id"),
        "mortality_records",
        ["daily_record_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mortality_records_flock_id"), "mortality_records", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_mortality_records_organization_id"),
        "mortality_records",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "occurrence_comments",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("occurrence_id", sa.Uuid(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("visibility", sa.String(length=20), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_occurrence_comments_created_by"),
        "occurrence_comments",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_occurrence_comments_occurrence_id"),
        "occurrence_comments",
        ["occurrence_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_occurrence_comments_organization_id"),
        "occurrence_comments",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "occurrence_media",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("occurrence_id", sa.Uuid(), nullable=False),
        sa.Column("media_id", sa.Uuid(), nullable=False),
        sa.Column("manual_transcription", sa.Text(), nullable=True),
        sa.Column("raw_transcription", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["media_id"],
            ["media_objects.id"],
        ),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["occurrences.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("occurrence_id", "media_id"),
    )
    op.create_index(
        op.f("ix_occurrence_media_media_id"), "occurrence_media", ["media_id"], unique=False
    )
    op.create_index(
        op.f("ix_occurrence_media_occurrence_id"),
        "occurrence_media",
        ["occurrence_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_occurrence_media_organization_id"),
        "occurrence_media",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "water_consumption_records",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("daily_record_id", sa.Uuid(), nullable=True),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("quantity_l", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["daily_record_id"],
            ["daily_records.id"],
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
        op.f("ix_water_consumption_records_daily_record_id"),
        "water_consumption_records",
        ["daily_record_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_water_consumption_records_flock_id"),
        "water_consumption_records",
        ["flock_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_water_consumption_records_organization_id"),
        "water_consumption_records",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_water_consumption_records_record_date"),
        "water_consumption_records",
        ["record_date"],
        unique=False,
    )
    op.create_table(
        "weight_measurements",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("daily_record_id", sa.Uuid(), nullable=True),
        sa.Column("flock_id", sa.Uuid(), nullable=False),
        sa.Column("average_weight_g", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("sample_size", sa.Integer(), nullable=True),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["daily_record_id"],
            ["daily_records.id"],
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
        op.f("ix_weight_measurements_daily_record_id"),
        "weight_measurements",
        ["daily_record_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_weight_measurements_flock_id"), "weight_measurements", ["flock_id"], unique=False
    )
    op.create_index(
        op.f("ix_weight_measurements_organization_id"),
        "weight_measurements",
        ["organization_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_weight_measurements_organization_id"), table_name="weight_measurements")
    op.drop_index(op.f("ix_weight_measurements_flock_id"), table_name="weight_measurements")
    op.drop_index(op.f("ix_weight_measurements_daily_record_id"), table_name="weight_measurements")
    op.drop_table("weight_measurements")
    op.drop_index(
        op.f("ix_water_consumption_records_record_date"), table_name="water_consumption_records"
    )
    op.drop_index(
        op.f("ix_water_consumption_records_organization_id"), table_name="water_consumption_records"
    )
    op.drop_index(
        op.f("ix_water_consumption_records_flock_id"), table_name="water_consumption_records"
    )
    op.drop_index(
        op.f("ix_water_consumption_records_daily_record_id"), table_name="water_consumption_records"
    )
    op.drop_table("water_consumption_records")
    op.drop_index(op.f("ix_occurrence_media_organization_id"), table_name="occurrence_media")
    op.drop_index(op.f("ix_occurrence_media_occurrence_id"), table_name="occurrence_media")
    op.drop_index(op.f("ix_occurrence_media_media_id"), table_name="occurrence_media")
    op.drop_table("occurrence_media")
    op.drop_index(op.f("ix_occurrence_comments_organization_id"), table_name="occurrence_comments")
    op.drop_index(op.f("ix_occurrence_comments_occurrence_id"), table_name="occurrence_comments")
    op.drop_index(op.f("ix_occurrence_comments_created_by"), table_name="occurrence_comments")
    op.drop_table("occurrence_comments")
    op.drop_index(op.f("ix_mortality_records_organization_id"), table_name="mortality_records")
    op.drop_index(op.f("ix_mortality_records_flock_id"), table_name="mortality_records")
    op.drop_index(op.f("ix_mortality_records_daily_record_id"), table_name="mortality_records")
    op.drop_table("mortality_records")
    op.drop_index(
        op.f("ix_feed_consumption_records_record_date"), table_name="feed_consumption_records"
    )
    op.drop_index(
        op.f("ix_feed_consumption_records_organization_id"), table_name="feed_consumption_records"
    )
    op.drop_index(
        op.f("ix_feed_consumption_records_flock_id"), table_name="feed_consumption_records"
    )
    op.drop_index(
        op.f("ix_feed_consumption_records_daily_record_id"), table_name="feed_consumption_records"
    )
    op.drop_table("feed_consumption_records")
    op.drop_index(op.f("ix_feed_alerts_organization_id"), table_name="feed_alerts")
    op.drop_index(op.f("ix_feed_alerts_feed_type_id"), table_name="feed_alerts")
    op.drop_index(op.f("ix_feed_alerts_farm_id"), table_name="feed_alerts")
    op.drop_index(op.f("ix_feed_alerts_alert_id"), table_name="feed_alerts")
    op.drop_table("feed_alerts")
    op.drop_index(
        op.f("ix_daily_record_revisions_organization_id"), table_name="daily_record_revisions"
    )
    op.drop_index(
        op.f("ix_daily_record_revisions_daily_record_id"), table_name="daily_record_revisions"
    )
    op.drop_index(op.f("ix_daily_record_revisions_created_by"), table_name="daily_record_revisions")
    op.drop_table("daily_record_revisions")
    op.drop_index(op.f("ix_cull_records_organization_id"), table_name="cull_records")
    op.drop_index(op.f("ix_cull_records_flock_id"), table_name="cull_records")
    op.drop_index(op.f("ix_cull_records_daily_record_id"), table_name="cull_records")
    op.drop_table("cull_records")
    op.drop_index(op.f("ix_alert_events_organization_id"), table_name="alert_events")
    op.drop_index(op.f("ix_alert_events_alert_id"), table_name="alert_events")
    op.drop_table("alert_events")
    op.drop_index(op.f("ix_action_plans_responsible_id"), table_name="action_plans")
    op.drop_index(op.f("ix_action_plans_organization_id"), table_name="action_plans")
    op.drop_index(op.f("ix_action_plans_occurrence_id"), table_name="action_plans")
    op.drop_table("action_plans")
    op.drop_index(op.f("ix_occurrences_team_id"), table_name="occurrences")
    op.drop_index(op.f("ix_occurrences_status"), table_name="occurrences")
    op.drop_index(op.f("ix_occurrences_organization_id"), table_name="occurrences")
    op.drop_index(op.f("ix_occurrences_farm_id"), table_name="occurrences")
    op.drop_index(op.f("ix_occurrences_created_by"), table_name="occurrences")
    op.drop_index(op.f("ix_occurrences_category"), table_name="occurrences")
    op.drop_index(op.f("ix_occurrences_assigned_to"), table_name="occurrences")
    op.drop_table("occurrences")
    op.drop_index(op.f("ix_notifications_team_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_target_user_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_target_role"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_severity"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_organization_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_flock_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_farm_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_deduplication_key"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_category"), table_name="notifications")
    op.drop_table("notifications")
    op.drop_index(
        op.f("ix_feed_demand_forecasts_organization_id"), table_name="feed_demand_forecasts"
    )
    op.drop_index(op.f("ix_feed_demand_forecasts_flock_id"), table_name="feed_demand_forecasts")
    op.drop_index(op.f("ix_feed_demand_forecasts_feed_type_id"), table_name="feed_demand_forecasts")
    op.drop_index(op.f("ix_feed_demand_forecasts_farm_id"), table_name="feed_demand_forecasts")
    op.drop_table("feed_demand_forecasts")
    op.drop_index(
        "uq_daily_records_confirmed",
        table_name="daily_records",
        postgresql_where=sa.text("confirmation_status = 'CONFIRMED'"),
        sqlite_where=sa.text("confirmation_status = 'CONFIRMED'"),
    )
    op.drop_index(op.f("ix_daily_records_source"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_record_date"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_poultry_house_id"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_organization_id"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_idempotency_key"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_flock_id"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_created_by"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_confirmation_status"), table_name="daily_records")
    op.drop_index(op.f("ix_daily_records_client_generated_id"), table_name="daily_records")
    op.drop_table("daily_records")
    op.drop_index(op.f("ix_alerts_team_id"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_status"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_severity"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_rule_id"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_organization_id"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_flock_id"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_farm_id"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_deduplication_key"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_category"), table_name="alerts")
    op.drop_table("alerts")
    op.drop_index(op.f("ix_flocks_status"), table_name="flocks")
    op.drop_index(op.f("ix_flocks_poultry_house_id"), table_name="flocks")
    op.drop_index(op.f("ix_flocks_organization_id"), table_name="flocks")
    op.drop_table("flocks")
    op.drop_index(
        op.f("ix_feed_inventory_movements_reference_id"), table_name="feed_inventory_movements"
    )
    op.drop_index(
        op.f("ix_feed_inventory_movements_organization_id"), table_name="feed_inventory_movements"
    )
    op.drop_index(
        op.f("ix_feed_inventory_movements_inventory_id"), table_name="feed_inventory_movements"
    )
    op.drop_table("feed_inventory_movements")
    op.drop_index(op.f("ix_user_farm_assignments_user_id"), table_name="user_farm_assignments")
    op.drop_index(
        op.f("ix_user_farm_assignments_organization_id"), table_name="user_farm_assignments"
    )
    op.drop_index(op.f("ix_user_farm_assignments_farm_id"), table_name="user_farm_assignments")
    op.drop_table("user_farm_assignments")
    op.drop_index(
        op.f("ix_technician_farm_assignments_technician_id"),
        table_name="technician_farm_assignments",
    )
    op.drop_index(
        op.f("ix_technician_farm_assignments_organization_id"),
        table_name="technician_farm_assignments",
    )
    op.drop_index(
        op.f("ix_technician_farm_assignments_farm_id"), table_name="technician_farm_assignments"
    )
    op.drop_table("technician_farm_assignments")
    op.drop_index(op.f("ix_technical_visits_technician_id"), table_name="technical_visits")
    op.drop_index(op.f("ix_technical_visits_scheduled_for"), table_name="technical_visits")
    op.drop_index(op.f("ix_technical_visits_organization_id"), table_name="technical_visits")
    op.drop_index(op.f("ix_technical_visits_farm_id"), table_name="technical_visits")
    op.drop_table("technical_visits")
    op.drop_index(op.f("ix_poultry_houses_organization_id"), table_name="poultry_houses")
    op.drop_index(op.f("ix_poultry_houses_farm_id"), table_name="poultry_houses")
    op.drop_table("poultry_houses")
    op.drop_index(op.f("ix_inbound_messages_user_id"), table_name="inbound_messages")
    op.drop_index(op.f("ix_inbound_messages_sender_phone"), table_name="inbound_messages")
    op.drop_index(op.f("ix_inbound_messages_provider_message_id"), table_name="inbound_messages")
    op.drop_index(op.f("ix_inbound_messages_processing_status"), table_name="inbound_messages")
    op.drop_index(op.f("ix_inbound_messages_payload_hash"), table_name="inbound_messages")
    op.drop_index(op.f("ix_inbound_messages_organization_id"), table_name="inbound_messages")
    op.drop_table("inbound_messages")
    op.drop_index(op.f("ix_feeding_phases_organization_id"), table_name="feeding_phases")
    op.drop_index(op.f("ix_feeding_phases_feeding_program_id"), table_name="feeding_phases")
    op.drop_index(op.f("ix_feeding_phases_feed_type_id"), table_name="feeding_phases")
    op.drop_table("feeding_phases")
    op.drop_index(op.f("ix_feed_inventories_organization_id"), table_name="feed_inventories")
    op.drop_index(op.f("ix_feed_inventories_feed_type_id"), table_name="feed_inventories")
    op.drop_index(op.f("ix_feed_inventories_farm_id"), table_name="feed_inventories")
    op.drop_table("feed_inventories")
    op.drop_index(op.f("ix_feed_deliveries_scheduled_for"), table_name="feed_deliveries")
    op.drop_index(op.f("ix_feed_deliveries_organization_id"), table_name="feed_deliveries")
    op.drop_index(op.f("ix_feed_deliveries_feed_type_id"), table_name="feed_deliveries")
    op.drop_index(op.f("ix_feed_deliveries_farm_id"), table_name="feed_deliveries")
    op.drop_table("feed_deliveries")
    op.drop_index(op.f("ix_conversation_states_state"), table_name="conversation_states")
    op.drop_index(op.f("ix_conversation_states_organization_id"), table_name="conversation_states")
    op.drop_index(op.f("ix_conversation_states_expires_at"), table_name="conversation_states")
    op.drop_index(op.f("ix_conversation_states_conversation_id"), table_name="conversation_states")
    op.drop_table("conversation_states")
    op.drop_index(op.f("ix_user_roles_user_id"), table_name="user_roles")
    op.drop_index(op.f("ix_user_roles_role_id"), table_name="user_roles")
    op.drop_index(op.f("ix_user_roles_organization_id"), table_name="user_roles")
    op.drop_table("user_roles")
    op.drop_index(op.f("ix_refresh_tokens_user_id"), table_name="refresh_tokens")
    op.drop_index(op.f("ix_refresh_tokens_organization_id"), table_name="refresh_tokens")
    op.drop_index(op.f("ix_refresh_tokens_expires_at"), table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_index(op.f("ix_push_subscriptions_user_id"), table_name="push_subscriptions")
    op.drop_index(op.f("ix_push_subscriptions_organization_id"), table_name="push_subscriptions")
    op.drop_table("push_subscriptions")
    op.drop_index(op.f("ix_operational_digests_target_user_id"), table_name="operational_digests")
    op.drop_index(op.f("ix_operational_digests_organization_id"), table_name="operational_digests")
    op.drop_table("operational_digests")
    op.drop_index(
        op.f("ix_notification_preferences_user_id"), table_name="notification_preferences"
    )
    op.drop_index(
        op.f("ix_notification_preferences_organization_id"), table_name="notification_preferences"
    )
    op.drop_table("notification_preferences")
    op.drop_index(op.f("ix_message_extractions_organization_id"), table_name="message_extractions")
    op.drop_table("message_extractions")
    op.drop_index(op.f("ix_media_objects_sha256"), table_name="media_objects")
    op.drop_index(op.f("ix_media_objects_organization_id"), table_name="media_objects")
    op.drop_table("media_objects")
    op.drop_index(op.f("ix_feeding_programs_organization_id"), table_name="feeding_programs")
    op.drop_table("feeding_programs")
    op.drop_index(op.f("ix_feed_types_organization_id"), table_name="feed_types")
    op.drop_table("feed_types")
    op.drop_index(op.f("ix_farms_team_id"), table_name="farms")
    op.drop_index(op.f("ix_farms_organization_id"), table_name="farms")
    op.drop_table("farms")
    op.drop_index(op.f("ix_conversations_user_id"), table_name="conversations")
    op.drop_index(op.f("ix_conversations_organization_id"), table_name="conversations")
    op.drop_index(op.f("ix_conversations_external_reference"), table_name="conversations")
    op.drop_index(op.f("ix_conversations_expires_at"), table_name="conversations")
    op.drop_table("conversations")
    op.drop_index(op.f("ix_audit_logs_organization_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_entity_type"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_entity_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_created_at"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_correlation_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_actor_user_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_action"), table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index(op.f("ix_alert_rules_severity"), table_name="alert_rules")
    op.drop_index(op.f("ix_alert_rules_organization_id"), table_name="alert_rules")
    op.drop_index(op.f("ix_alert_rules_enabled"), table_name="alert_rules")
    op.drop_index(op.f("ix_alert_rules_code"), table_name="alert_rules")
    op.drop_index(op.f("ix_alert_rules_category"), table_name="alert_rules")
    op.drop_table("alert_rules")
    op.drop_index(op.f("ix_users_team_id"), table_name="users")
    op.drop_index(op.f("ix_users_phone"), table_name="users")
    op.drop_index(op.f("ix_users_organization_id"), table_name="users")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
    op.drop_index(op.f("ix_teams_organization_id"), table_name="teams")
    op.drop_table("teams")
    op.drop_index(op.f("ix_outbox_events_status"), table_name="outbox_events")
    op.drop_index(op.f("ix_outbox_events_organization_id"), table_name="outbox_events")
    op.drop_index(op.f("ix_outbox_events_idempotency_key"), table_name="outbox_events")
    op.drop_index(op.f("ix_outbox_events_event_type"), table_name="outbox_events")
    op.drop_index(op.f("ix_outbox_events_correlation_id"), table_name="outbox_events")
    op.drop_index(op.f("ix_outbox_events_available_at"), table_name="outbox_events")
    op.drop_index(op.f("ix_outbox_events_aggregate_id"), table_name="outbox_events")
    op.drop_table("outbox_events")
    op.drop_index(op.f("ix_outbound_messages_recipient_phone"), table_name="outbound_messages")
    op.drop_index(op.f("ix_outbound_messages_provider_message_id"), table_name="outbound_messages")
    op.drop_index(op.f("ix_outbound_messages_organization_id"), table_name="outbound_messages")
    op.drop_index(op.f("ix_outbound_messages_correlation_id"), table_name="outbound_messages")
    op.drop_table("outbound_messages")
    op.drop_table("roles")
    op.drop_table("organizations")
