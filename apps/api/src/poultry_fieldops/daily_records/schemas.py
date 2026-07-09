import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class DailyRecordCreate(BaseModel):
    """Daily mortality and cull record submitted by the assigned farm worker."""

    model_config = ConfigDict(extra="forbid")

    flock_id: uuid.UUID
    poultry_house_id: uuid.UUID
    record_date: date
    mortality_count: int = Field(ge=0)
    cull_count: int = Field(ge=0)
    source: str = Field(default="APP", pattern="^(APP|WHATSAPP|API|IMPORT)$")
    confirmation_status: str = Field(
        default="CONFIRMED", pattern="^(DRAFT|PENDING|CONFIRMED|REJECTED)$"
    )
    client_generated_id: uuid.UUID
    idempotency_key: str = Field(min_length=8, max_length=120)


class DailyRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    flock_id: uuid.UUID
    poultry_house_id: uuid.UUID
    record_date: date
    bird_age_days: int
    mortality_count: int
    cull_count: int
    estimated_live_birds: int | None
    source: str
    confirmation_status: str
    client_generated_id: uuid.UUID
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class DailyRecordCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    changes: dict[str, int]
    reason: str = Field(min_length=5, max_length=1000)
    source: str = Field(default="APP", pattern="^(APP|WHATSAPP|API|IMPORT)$")
