import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class OccurrenceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    farm_id: uuid.UUID
    poultry_house_id: uuid.UUID | None = None
    flock_id: uuid.UUID | None = None
    category: str = Field(pattern="^(birds|feed|equipment|other)$")
    description: str = Field(min_length=3, max_length=5000)
    source: str = Field(default="APP", pattern="^(APP|WHATSAPP|API)$")


class OccurrenceStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(OPEN|AWAITING_TECHNICIAN|AWAITING_FARM_WORKER|VISIT_SCHEDULED|IN_PROGRESS|RESOLVED|CLOSED|REOPENED)$"
    )
    reason: str = Field(min_length=3, max_length=1000)


class OccurrenceCommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    visibility: str = Field(default="FARM_WORKER", pattern="^(INTERNAL|FARM_WORKER)$")


class ManualTranscriptionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


class OccurrenceRead(BaseModel):
    id: uuid.UUID
    farm_id: uuid.UUID
    poultry_house_id: uuid.UUID | None
    flock_id: uuid.UUID | None
    category: str
    status: str
    description: str
    source: str
    assigned_to: uuid.UUID | None
    created_by: uuid.UUID
    created_at: datetime
