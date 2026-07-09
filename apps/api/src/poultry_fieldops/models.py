from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from poultry_fieldops.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class IdMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class Organization(Base, IdMixin, TimestampMixin):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(160), unique=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    settings: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)


class Team(Base, IdMixin, TimestampMixin):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Role(Base, IdMixin, TimestampMixin):
    __tablename__ = "roles"

    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    permissions: Mapped[list[str]] = mapped_column(JSON, default=list)


class User(Base, IdMixin, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("organization_id", "email"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    team_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("teams.id"), index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(254), index=True)
    phone: Mapped[str | None] = mapped_column(String(32), index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    locale: Mapped[str] = mapped_column(String(10), default="pt-BR")
    timezone: Mapped[str] = mapped_column(String(64), default="America/Sao_Paulo")
    token_version: Mapped[int] = mapped_column(Integer, default=1)


class UserRole(Base, IdMixin, TimestampMixin):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), index=True)


class Farm(Base, IdMixin, TimestampMixin):
    __tablename__ = "farms"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(2))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class PoultryHouse(Base, IdMixin, TimestampMixin):
    __tablename__ = "poultry_houses"
    __table_args__ = (UniqueConstraint("farm_id", "name"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    capacity: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class Flock(Base, IdMixin, TimestampMixin):
    __tablename__ = "flocks"
    __table_args__ = (UniqueConstraint("organization_id", "code"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("poultry_houses.id"), index=True)
    code: Mapped[str] = mapped_column(String(80))
    production_type: Mapped[str] = mapped_column(
        String(30), default="BROILER", server_default="BROILER"
    )
    sex: Mapped[str] = mapped_column(String(20), default="MIXED", server_default="MIXED")
    genetic_line: Mapped[str | None] = mapped_column(String(80))
    placed_at: Mapped[date] = mapped_column(Date, index=True)
    placement_time: Mapped[time | None] = mapped_column(Time)
    hatch_date: Mapped[date | None] = mapped_column(Date)
    expected_withdrawal_date: Mapped[date | None] = mapped_column(Date)
    initial_bird_count: Mapped[int] = mapped_column(Integer)
    received_bird_count: Mapped[int | None] = mapped_column(Integer)
    initial_average_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    initial_feed_stock_kg: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    breeder_farm: Mapped[str | None] = mapped_column(String(160))
    breeder_flock: Mapped[str | None] = mapped_column(String(100))
    hatchery: Mapped[str | None] = mapped_column(String(160))
    source_location: Mapped[str | None] = mapped_column(String(180))
    transport_reference: Mapped[str | None] = mapped_column(String(120))
    driver_name: Mapped[str | None] = mapped_column(String(160))
    vehicle_description: Mapped[str | None] = mapped_column(String(120))
    vehicle_plate: Mapped[str | None] = mapped_column(String(20))
    transport_mortality: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    litter_type: Mapped[str | None] = mapped_column(String(100))
    litter_condition: Mapped[str | None] = mapped_column(String(100))
    schedule_template_code: Mapped[str | None] = mapped_column(String(80))
    calculation_profile_code: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", index=True)
    closed_at: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class UserFarmAssignment(Base, IdMixin, TimestampMixin):
    __tablename__ = "user_farm_assignments"
    __table_args__ = (UniqueConstraint("user_id", "farm_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    scope: Mapped[str] = mapped_column(String(30), default="READ_WRITE")


class TechnicianFarmAssignment(Base, IdMixin, TimestampMixin):
    __tablename__ = "technician_farm_assignments"
    __table_args__ = (UniqueConstraint("technician_id", "farm_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    technician_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class DailyRecord(Base, IdMixin, TimestampMixin):
    __tablename__ = "daily_records"
    __table_args__ = (
        Index(
            "uq_daily_records_confirmed",
            "organization_id",
            "flock_id",
            "poultry_house_id",
            "record_date",
            unique=True,
            postgresql_where=text("confirmation_status = 'CONFIRMED'"),
            sqlite_where=text("confirmation_status = 'CONFIRMED'"),
        ),
        UniqueConstraint("organization_id", "client_generated_id"),
        UniqueConstraint("organization_id", "idempotency_key"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("poultry_houses.id"), index=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    bird_age_days: Mapped[int] = mapped_column(Integer)
    mortality_count: Mapped[int | None] = mapped_column(Integer)
    cull_count: Mapped[int | None] = mapped_column(Integer)
    estimated_live_birds: Mapped[int | None] = mapped_column(Integer)
    feed_consumption_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    water_consumption_l: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    feed_stock_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    min_temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    max_temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    average_temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    average_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    observations: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="APP", index=True)
    confirmation_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    client_generated_id: Mapped[uuid.UUID] = mapped_column(index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    data_quality: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)


class DailyRecordRevision(Base, IdMixin, TimestampMixin):
    __tablename__ = "daily_record_revisions"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    daily_record_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("daily_records.id"), index=True)
    field_name: Mapped[str] = mapped_column(String(80))
    previous_value: Mapped[object | None] = mapped_column(JSON)
    new_value: Mapped[object | None] = mapped_column(JSON)
    reason: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)


class MortalityRecord(Base, IdMixin, TimestampMixin):
    __tablename__ = "mortality_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    daily_record_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("daily_records.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    count: Mapped[int] = mapped_column(Integer)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class CullRecord(Base, IdMixin, TimestampMixin):
    __tablename__ = "cull_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    daily_record_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("daily_records.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    count: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedConsumptionRecord(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_consumption_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    daily_record_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("daily_records.id"), index=True
    )
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    feed_type_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("feed_types.id"))
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    record_date: Mapped[date] = mapped_column(Date, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class WaterConsumptionRecord(Base, IdMixin, TimestampMixin):
    __tablename__ = "water_consumption_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    daily_record_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("daily_records.id"), index=True
    )
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    quantity_l: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    record_date: Mapped[date] = mapped_column(Date, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class WeightMeasurement(Base, IdMixin, TimestampMixin):
    __tablename__ = "weight_measurements"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    daily_record_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("daily_records.id"), index=True
    )
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("poultry_houses.id"))
    measurement_date: Mapped[date | None] = mapped_column(Date, index=True)
    bird_age_days: Mapped[int | None] = mapped_column(Integer)
    average_weight_g: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    minimum_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    maximum_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    male_average_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    female_average_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    uniformity_percentage: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    sample_size: Mapped[int | None] = mapped_column(Integer)
    method: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="APP", server_default="APP")
    confirmation_status: Mapped[str] = mapped_column(
        String(20), default="CONFIRMED", server_default="CONFIRMED"
    )
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class Occurrence(Base, IdMixin, TimestampMixin):
    __tablename__ = "occurrences"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("poultry_houses.id"))
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"))
    category: Mapped[str] = mapped_column(String(40), index=True)
    perceived_urgency: Mapped[str] = mapped_column(String(20), default="ATTENTION")
    status: Mapped[str] = mapped_column(String(40), default="OPEN", index=True)
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="APP")
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MediaObject(Base, IdMixin, TimestampMixin):
    __tablename__ = "media_objects"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    thumbnail_key: Mapped[str | None] = mapped_column(String(500))
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    media_kind: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class OccurrenceMedia(Base, IdMixin, TimestampMixin):
    __tablename__ = "occurrence_media"
    __table_args__ = (UniqueConstraint("occurrence_id", "media_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    occurrence_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("occurrences.id"), index=True)
    media_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("media_objects.id"), index=True)
    manual_transcription: Mapped[str | None] = mapped_column(Text)
    raw_transcription: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)


class OccurrenceComment(Base, IdMixin, TimestampMixin):
    __tablename__ = "occurrence_comments"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    occurrence_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("occurrences.id"), index=True)
    body: Mapped[str] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(String(20), default="INTERNAL")
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)


class TechnicalVisit(Base, IdMixin, TimestampMixin):
    __tablename__ = "technical_visits"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"), index=True)
    technician_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), default="SCHEDULED")
    reason: Mapped[str | None] = mapped_column(String(180))
    findings: Mapped[str | None] = mapped_column(Text)
    actions_taken: Mapped[str | None] = mapped_column(Text)
    next_follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class ActionPlan(Base, IdMixin, TimestampMixin):
    __tablename__ = "action_plans"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    occurrence_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("occurrences.id"), index=True
    )
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    responsible_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), default="OPEN")
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class AlertRule(Base, IdMixin, TimestampMixin):
    __tablename__ = "alert_rules"
    __table_args__ = (UniqueConstraint("organization_id", "code", "rule_version"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    code: Mapped[str] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(30), index=True)
    metric: Mapped[str] = mapped_column(String(80))
    operator: Mapped[str] = mapped_column(String(20))
    threshold: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    threshold_unit: Mapped[str] = mapped_column(String(30))
    time_window: Mapped[str | None] = mapped_column(String(40))
    comparison_period: Mapped[str | None] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(20), index=True)
    target_roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    jurisdiction: Mapped[str | None] = mapped_column(String(30))
    source_reference: Mapped[str | None] = mapped_column(Text)
    effective_from: Mapped[date] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    rule_version: Mapped[int] = mapped_column(Integer, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    regulatory_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    parameters: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class Alert(Base, IdMixin, TimestampMixin):
    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("organization_id", "deduplication_key"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    team_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("teams.id"), index=True)
    farm_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("farms.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("poultry_houses.id"))
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"), index=True)
    rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("alert_rules.id"), index=True)
    severity: Mapped[str] = mapped_column(String(20), index=True)
    category: Mapped[str] = mapped_column(String(30), index=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="OPEN", index=True)
    deduplication_key: Mapped[str] = mapped_column(String(200), index=True)
    requires_acknowledgement: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict[str, object]] = mapped_column("metadata", JSON, default=dict)


class AlertEvent(Base, IdMixin, TimestampMixin):
    __tablename__ = "alert_events"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    alert_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("alerts.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class Notification(Base, IdMixin, TimestampMixin):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("organization_id", "deduplication_key", "target_user_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    team_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("teams.id"), index=True)
    farm_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("farms.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("poultry_houses.id"))
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"), index=True)
    source_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    target_role: Mapped[str | None] = mapped_column(String(50), index=True)
    type: Mapped[str] = mapped_column(String(50))
    category: Mapped[str] = mapped_column(String(30), index=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20), index=True)
    channels: Mapped[list[str]] = mapped_column(JSON, default=list)
    delivery_status: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    action_url: Mapped[str | None] = mapped_column(String(500))
    metadata_json: Mapped[dict[str, object]] = mapped_column("metadata", JSON, default=dict)
    deduplication_key: Mapped[str] = mapped_column(String(200), index=True)


class NotificationPreference(Base, IdMixin, TimestampMixin):
    __tablename__ = "notification_preferences"
    __table_args__ = (UniqueConstraint("user_id", "category"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    category: Mapped[str] = mapped_column(String(30))
    channels: Mapped[list[str]] = mapped_column(JSON, default=list)
    quiet_hours: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class PushSubscription(Base, IdMixin, TimestampMixin):
    __tablename__ = "push_subscriptions"
    __table_args__ = (UniqueConstraint("user_id", "endpoint_hash"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    endpoint: Mapped[str] = mapped_column(Text)
    endpoint_hash: Mapped[str] = mapped_column(String(64))
    p256dh: Mapped[str] = mapped_column(Text)
    auth: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Conversation(Base, IdMixin, TimestampMixin):
    __tablename__ = "conversations"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    channel: Mapped[str] = mapped_column(String(20), default="WHATSAPP")
    external_reference: Mapped[str] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ConversationState(Base, IdMixin, TimestampMixin):
    __tablename__ = "conversation_states"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.id"), index=True)
    state: Mapped[str] = mapped_column(String(40), index=True)
    context: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class InboundMessage(Base, IdMixin, TimestampMixin):
    __tablename__ = "inbound_messages"
    __table_args__ = (UniqueConstraint("provider_message_id"),)

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id"), index=True
    )
    provider_message_id: Mapped[str] = mapped_column(String(160), index=True)
    sender_phone: Mapped[str] = mapped_column(String(32), index=True)
    recipient_phone: Mapped[str | None] = mapped_column(String(32))
    provider_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    message_type: Mapped[str] = mapped_column(String(30))
    raw_payload: Mapped[dict[str, object]] = mapped_column(JSON)
    normalized_content: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    media_reference: Mapped[str | None] = mapped_column(String(500))
    processing_status: Mapped[str] = mapped_column(String(30), default="RECEIVED", index=True)
    delivery_status: Mapped[str | None] = mapped_column(String(30))
    payload_hash: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("conversations.id"))
    extraction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("message_extractions.id"))


class OutboundMessage(Base, IdMixin, TimestampMixin):
    __tablename__ = "outbound_messages"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(160), index=True)
    recipient_phone: Mapped[str] = mapped_column(String(32), index=True)
    message_type: Mapped[str] = mapped_column(String(30))
    content: Mapped[dict[str, object]] = mapped_column(JSON)
    delivery_status: Mapped[str] = mapped_column(String(30), default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    correlation_id: Mapped[str] = mapped_column(String(100), index=True)


class MessageExtraction(Base, IdMixin, TimestampMixin):
    __tablename__ = "message_extractions"

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id"), index=True
    )
    provider: Mapped[str] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(30))
    schema_version: Mapped[str] = mapped_column(String(30))
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    raw_input: Mapped[str] = mapped_column(Text)
    raw_output: Mapped[str | None] = mapped_column(Text)
    validated_output: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OperationalDigest(Base, IdMixin, TimestampMixin):
    __tablename__ = "operational_digests"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    target_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    digest_type: Mapped[str] = mapped_column(String(30))
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    content: Mapped[dict[str, object]] = mapped_column(JSON)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FeedType(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_types"
    __table_args__ = (UniqueConstraint("organization_id", "name"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(60))
    unit: Mapped[str] = mapped_column(String(20), default="kg")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class FeedingProgram(Base, IdMixin, TimestampMixin):
    __tablename__ = "feeding_programs"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    source: Mapped[str] = mapped_column(String(180))
    version: Mapped[int] = mapped_column(Integer, default=1)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedingPhase(Base, IdMixin, TimestampMixin):
    __tablename__ = "feeding_phases"
    __table_args__ = (UniqueConstraint("feeding_program_id", "start_age_days", "end_age_days"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    feeding_program_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feeding_programs.id"), index=True
    )
    feed_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_types.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    start_age_days: Mapped[int] = mapped_column(Integer)
    end_age_days: Mapped[int] = mapped_column(Integer)
    expected_daily_consumption_per_bird_kg: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedInventory(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_inventories"
    __table_args__ = (UniqueConstraint("organization_id", "farm_id", "feed_type_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    feed_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_types.id"), index=True)
    available_stock_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0)
    safety_stock_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0)
    last_counted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedInventoryMovement(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_inventory_movements"
    __table_args__ = (UniqueConstraint("organization_id", "idempotency_key"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    inventory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_inventories.id"), index=True)
    movement_type: Mapped[str] = mapped_column(String(30))
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    reference_type: Mapped[str | None] = mapped_column(String(40))
    reference_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedDelivery(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_deliveries"
    __table_args__ = (
        Index(
            "ix_feed_deliveries_org_status_schedule",
            "organization_id",
            "status",
            "scheduled_for",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"), index=True)
    silo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("silos.id"), index=True)
    feed_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_types.id"), index=True)
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), default="SCHEDULED")
    source_reference: Mapped[str | None] = mapped_column(String(160))
    document_reference: Mapped[str | None] = mapped_column(String(160))
    notes: Mapped[str | None] = mapped_column(Text)
    received_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedDeliveryStatusHistory(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_delivery_status_history"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_deliveries.id"), index=True)
    previous_status: Mapped[str | None] = mapped_column(String(30))
    new_status: Mapped[str] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)


class FeedDemandForecast(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_demand_forecasts"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    feed_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_types.id"), index=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    estimated_live_birds: Mapped[int] = mapped_column(Integer)
    expected_daily_consumption_per_bird_kg: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    projected_requirement_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    available_stock_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    projected_shortage_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    parameters: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedAlert(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_alerts"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    feed_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_types.id"), index=True)
    alert_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("alerts.id"), index=True)
    forecast_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("feed_demand_forecasts.id"))


class Silo(Base, IdMixin, TimestampMixin):
    __tablename__ = "silos"
    __table_args__ = (UniqueConstraint("farm_id", "name"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("poultry_houses.id"))
    name: Mapped[str] = mapped_column(String(100))
    capacity_kg: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    layer_count: Mapped[int] = mapped_column(Integer, default=8, server_default="8")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedStockSnapshot(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_stock_snapshots"
    __table_args__ = (
        Index(
            "ix_feed_stock_snapshots_org_farm_measured",
            "organization_id",
            "farm_id",
            "measured_at",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"), index=True)
    silo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("silos.id"), index=True)
    feed_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_types.id"), index=True)
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    level_index: Mapped[int | None] = mapped_column(Integer)
    fill_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    measurement_method: Mapped[str] = mapped_column(String(50), default="ESTIMATED")
    data_quality: Mapped[str] = mapped_column(String(30), default="ESTIMATED")
    notes: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="APP")
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FeedRequest(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_requests"
    __table_args__ = (
        Index(
            "ix_feed_requests_org_status_date",
            "organization_id",
            "status",
            "desired_delivery_date",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    silo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("silos.id"))
    feed_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_types.id"), index=True)
    requested_quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    current_stock_kg: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    desired_delivery_date: Mapped[date] = mapped_column(Date, index=True)
    urgency: Mapped[str] = mapped_column(String(20), default="NORMAL")
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="SUBMITTED", index=True)
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    linked_delivery_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("feed_deliveries.id"))


class FeedRequestStatusHistory(Base, IdMixin, TimestampMixin):
    __tablename__ = "feed_request_status_history"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    feed_request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("feed_requests.id"), index=True)
    previous_status: Mapped[str | None] = mapped_column(String(30))
    new_status: Mapped[str] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class ScheduledActivity(Base, IdMixin, TimestampMixin):
    __tablename__ = "scheduled_activities"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"), index=True)
    activity_type: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)
    priority: Mapped[str] = mapped_column(String(20), default="NORMAL")
    execution_role: Mapped[str] = mapped_column(
        String(30), default="TECHNICIAN", server_default="TECHNICIAN"
    )
    all_day: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completion_notes: Mapped[str | None] = mapped_column(Text)
    source_template: Mapped[str | None] = mapped_column(String(80))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class ScheduledActivityHistory(Base, IdMixin, TimestampMixin):
    __tablename__ = "scheduled_activity_history"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    activity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scheduled_activities.id"), index=True
    )
    previous_status: Mapped[str | None] = mapped_column(String(30))
    new_status: Mapped[str] = mapped_column(String(30))
    previous_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    new_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    previous_priority: Mapped[str | None] = mapped_column(String(20))
    new_priority: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(Text)
    changed_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)


class TechnicalDiaryEntry(Base, IdMixin, TimestampMixin):
    __tablename__ = "technical_diary_entries"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("flocks.id"), index=True)
    technician_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    entry_type: Mapped[str] = mapped_column(String(40), index=True)
    description: Mapped[str] = mapped_column(Text)
    findings: Mapped[str | None] = mapped_column(Text)
    actions_taken: Mapped[str | None] = mapped_column(Text)
    next_follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    occurrence_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("occurrences.id"))
    activity_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("scheduled_activities.id"))
    visibility: Mapped[str] = mapped_column(String(20), default="TEAM")
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class Necropsy(Base, IdMixin, TimestampMixin):
    __tablename__ = "necropsies"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    visit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("technical_visits.id"))
    activity_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("scheduled_activities.id"))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    bird_age_days: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(40))
    birds_evaluated: Mapped[int] = mapped_column(Integer)
    technical_conclusion: Mapped[str | None] = mapped_column(Text)
    samples_collected: Mapped[str | None] = mapped_column(Text)
    recommended_follow_up: Mapped[str | None] = mapped_column(Text)
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responsible_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class NecropsyFinding(Base, IdMixin, TimestampMixin):
    __tablename__ = "necropsy_findings"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    necropsy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("necropsies.id"), index=True)
    category: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str | None] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class SwabCollection(Base, IdMixin, TimestampMixin):
    __tablename__ = "swab_collections"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farms.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    activity_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("scheduled_activities.id"))
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collection_type: Mapped[str] = mapped_column(String(80), default="SWAB")
    sample_count: Mapped[int | None] = mapped_column(Integer)
    laboratory: Mapped[str | None] = mapped_column(String(160))
    protocol_reference: Mapped[str | None] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(30), default="SCHEDULED", index=True)
    result_reference: Mapped[str | None] = mapped_column(String(180))
    notes: Mapped[str | None] = mapped_column(Text)
    responsible_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class MedicationRecord(Base, IdMixin, TimestampMixin):
    __tablename__ = "medication_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    necropsy_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("necropsies.id"))
    responsible_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    reason: Mapped[str] = mapped_column(Text)
    product: Mapped[str] = mapped_column(String(160))
    dose: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    dose_unit: Mapped[str | None] = mapped_column(String(30))
    administration_route: Mapped[str | None] = mapped_column(String(80))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    withdrawal_period_days: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="PLANNED")
    supporting_document: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FlockWithdrawal(Base, IdMixin, TimestampMixin):
    __tablename__ = "flock_withdrawals"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    withdrawal_type: Mapped[str] = mapped_column(String(20), default="FINAL")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    bird_count: Mapped[int] = mapped_column(Integer)
    average_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    destination: Mapped[str | None] = mapped_column(String(180))
    document_reference: Mapped[str | None] = mapped_column(String(160))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class FlockCloseout(Base, IdMixin, TimestampMixin):
    __tablename__ = "flock_closeouts"
    __table_args__ = (UniqueConstraint("flock_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    closed_on: Mapped[date] = mapped_column(Date)
    final_bird_count: Mapped[int | None] = mapped_column(Integer)
    cumulative_mortality: Mapped[int] = mapped_column(Integer)
    cumulative_culls: Mapped[int] = mapped_column(Integer)
    mortality_percentage: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    viability_percentage: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    final_average_weight_g: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    accumulated_feed_kg: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    apparent_feed_conversion: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))
    calculation_profile_code: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)
    confirmed_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class InterFlockPeriod(Base, IdMixin, TimestampMixin):
    __tablename__ = "inter_flock_periods"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    poultry_house_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("poultry_houses.id"), index=True)
    previous_flock_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("flocks.id"), index=True)
    started_on: Mapped[date] = mapped_column(Date)
    expected_next_placement: Mapped[date | None] = mapped_column(Date)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class InterFlockTask(Base, IdMixin, TimestampMixin):
    __tablename__ = "inter_flock_tasks"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    inter_flock_period_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inter_flock_periods.id"), index=True
    )
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text)
    due_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), default="PENDING")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evidence_media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_objects.id"))
    completion_notes: Mapped[str | None] = mapped_column(Text)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class OutboxEvent(Base, IdMixin, TimestampMixin):
    __tablename__ = "outbox_events"
    __table_args__ = (UniqueConstraint("organization_id", "idempotency_key"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(80), index=True)
    aggregate_type: Mapped[str] = mapped_column(String(80))
    aggregate_id: Mapped[uuid.UUID] = mapped_column(index=True)
    payload: Mapped[dict[str, object]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[str | None] = mapped_column(String(120))
    last_error: Mapped[str | None] = mapped_column(Text)
    correlation_id: Mapped[str] = mapped_column(String(100), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), index=True)


class AuditLog(Base, IdMixin):
    __tablename__ = "audit_logs"

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id"), index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(100), index=True)
    entity_type: Mapped[str] = mapped_column(String(80), index=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    before: Mapped[dict[str, object] | None] = mapped_column(JSON)
    after: Mapped[dict[str, object] | None] = mapped_column(JSON)
    reason: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(30))
    correlation_id: Mapped[str] = mapped_column(String(100), index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )


class RefreshToken(Base, IdMixin, TimestampMixin):
    __tablename__ = "refresh_tokens"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
