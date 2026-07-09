import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

FlockSex = Literal["MALE", "FEMALE", "MIXED"]
FlockStatus = Literal[
    "PLANNED",
    "PLACEMENT_PENDING",
    "ACTIVE",
    "PARTIAL_WITHDRAWAL",
    "CLOSING",
    "CLOSED",
    "CANCELLED",
]


class FlockCreate(BaseModel):
    poultry_house_id: uuid.UUID
    code: str = Field(min_length=2, max_length=80)
    production_type: str = Field(default="BROILER", max_length=30)
    sex: FlockSex = "MIXED"
    genetic_line: str | None = Field(default=None, max_length=80)
    placed_at: date
    placement_time: time | None = None
    hatch_date: date | None = None
    expected_withdrawal_date: date | None = None
    initial_bird_count: int = Field(gt=0)
    received_bird_count: int | None = Field(default=None, gt=0)
    initial_average_weight_g: Decimal | None = Field(default=None, gt=0)
    initial_feed_stock_kg: Decimal | None = Field(default=None, ge=0)
    breeder_farm: str | None = Field(default=None, max_length=160)
    breeder_flock: str | None = Field(default=None, max_length=100)
    hatchery: str | None = Field(default=None, max_length=160)
    source_location: str | None = Field(default=None, max_length=180)
    transport_reference: str | None = Field(default=None, max_length=120)
    driver_name: str | None = Field(default=None, max_length=160)
    vehicle_description: str | None = Field(default=None, max_length=120)
    vehicle_plate: str | None = Field(default=None, max_length=20)
    transport_mortality: int = Field(default=0, ge=0)
    litter_type: str | None = Field(default=None, max_length=100)
    litter_condition: str | None = Field(default=None, max_length=100)
    schedule_template_code: str | None = Field(default=None, max_length=80)
    calculation_profile_code: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=3000)
    status: FlockStatus = "ACTIVE"

    @model_validator(mode="after")
    def validate_dates(self) -> "FlockCreate":
        if self.hatch_date and self.hatch_date > self.placed_at:
            raise ValueError("A data de eclosão não pode ser posterior ao alojamento.")
        if self.expected_withdrawal_date and self.expected_withdrawal_date <= self.placed_at:
            raise ValueError("A retirada prevista deve ser posterior ao alojamento.")
        if self.received_bird_count and self.transport_mortality > self.received_bird_count:
            raise ValueError("A mortalidade de transporte não pode exceder as aves recebidas.")
        return self


class WeightCreate(BaseModel):
    measurement_date: date
    average_weight_g: Decimal = Field(gt=0)
    sample_size: int | None = Field(default=None, gt=0)
    minimum_weight_g: Decimal | None = Field(default=None, gt=0)
    maximum_weight_g: Decimal | None = Field(default=None, gt=0)
    male_average_weight_g: Decimal | None = Field(default=None, gt=0)
    female_average_weight_g: Decimal | None = Field(default=None, gt=0)
    uniformity_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    method: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)
    source: Literal["APP", "WHATSAPP", "API", "IMPORT"] = "APP"


class SiloCreate(BaseModel):
    farm_id: uuid.UUID
    poultry_house_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=100)
    capacity_kg: Decimal | None = Field(default=None, gt=0)
    layer_count: int = Field(default=8, ge=1, le=30)


class FeedDeliveryCreate(BaseModel):
    silo_id: uuid.UUID | None = None
    feed_type_id: uuid.UUID
    quantity_kg: Decimal = Field(gt=0)
    delivered_at: datetime
    source_reference: str | None = Field(default=None, max_length=160)
    document_reference: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=2000)


class FeedStockCreate(BaseModel):
    silo_id: uuid.UUID
    feed_type_id: uuid.UUID
    quantity_kg: Decimal | None = Field(default=None, ge=0)
    level_index: int | None = Field(default=None, ge=0, le=30)
    measured_at: datetime
    measurement_method: Literal["VISUAL_LAYER", "ESTIMATED_KG", "MEASURED", "SENSOR"] = (
        "VISUAL_LAYER"
    )
    notes: str | None = Field(default=None, max_length=2000)
    source: Literal["APP", "WHATSAPP", "API", "IMPORT"] = "APP"

    @model_validator(mode="after")
    def validate_stock_input(self) -> "FeedStockCreate":
        if self.quantity_kg is None and self.level_index is None:
            raise ValueError("Informe o peso aproximado ou a camada atual do silo.")
        if self.measurement_method == "VISUAL_LAYER" and self.level_index is None:
            raise ValueError("A camada do silo é obrigatória para estimativa visual.")
        return self


class FeedRequestCreate(BaseModel):
    silo_id: uuid.UUID | None = None
    feed_type_id: uuid.UUID
    requested_quantity_kg: Decimal = Field(gt=0)
    current_stock_kg: Decimal | None = Field(default=None, ge=0)
    desired_delivery_date: date
    urgency: Literal["NORMAL", "ATTENTION", "URGENT"] = "NORMAL"
    reason: str | None = Field(default=None, max_length=2000)


class FeedRequestStatusUpdate(BaseModel):
    status: Literal["RECEIVED", "UNDER_REVIEW", "CANCELLED"]
    note: str | None = Field(default=None, max_length=2000)
    linked_delivery_id: uuid.UUID | None = None


class ActivityCreate(BaseModel):
    activity_type: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=3000)
    due_at: datetime
    assigned_to: uuid.UUID | None = None
    priority: Literal["LOW", "NORMAL", "HIGH", "URGENT"] = "NORMAL"
    execution_role: Literal["TECHNICIAN", "FARM_WORKER"] = "TECHNICIAN"
    all_day: bool = False


class ActivityComplete(BaseModel):
    completion_notes: str | None = Field(default=None, max_length=3000)


class DiaryEntryCreate(BaseModel):
    entry_type: Literal[
        "TECHNICAL_VISIT",
        "REMOTE_FOLLOW_UP",
        "OBSERVATION",
        "GUIDANCE",
        "PENDING_ACTION",
        "INTERNAL_NOTE",
        "FARM_WORKER_CONTACT",
        "MANAGEMENT_FOLLOW_UP",
    ]
    description: str = Field(min_length=2, max_length=5000)
    findings: str | None = Field(default=None, max_length=5000)
    actions_taken: str | None = Field(default=None, max_length=5000)
    next_follow_up_at: datetime | None = None
    occurrence_id: uuid.UUID | None = None
    activity_id: uuid.UUID | None = None
    visibility: Literal["TEAM", "MANAGEMENT", "PRIVATE"] = "TEAM"


class NecropsyFindingInput(BaseModel):
    category: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=2, max_length=3000)
    severity: Literal["MILD", "MODERATE", "SEVERE"] | None = None


class NecropsyCreate(BaseModel):
    occurred_at: datetime
    reason: Literal["SCHEDULED", "MORTALITY_INCREASE", "CLINICAL_OBSERVATION", "FOLLOW_UP", "OTHER"]
    birds_evaluated: int = Field(gt=0)
    findings: list[NecropsyFindingInput] = Field(default_factory=list, max_length=30)
    technical_conclusion: str | None = Field(default=None, max_length=5000)
    samples_collected: str | None = Field(default=None, max_length=3000)
    recommended_follow_up: str | None = Field(default=None, max_length=3000)
    next_review_at: datetime | None = None
    visit_id: uuid.UUID | None = None
    activity_id: uuid.UUID | None = None
    responsible_user_id: uuid.UUID | None = None


class MedicationCreate(BaseModel):
    necropsy_id: uuid.UUID | None = None
    responsible_user_id: uuid.UUID
    reason: str = Field(min_length=2, max_length=3000)
    product: str = Field(min_length=2, max_length=160)
    dose: Decimal | None = Field(default=None, gt=0)
    dose_unit: str | None = Field(default=None, max_length=30)
    administration_route: str | None = Field(default=None, max_length=80)
    start_date: date
    end_date: date | None = None
    withdrawal_period_days: int | None = Field(default=None, ge=0)
    supporting_document: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=3000)


class SwabCreate(BaseModel):
    scheduled_for: datetime
    collection_type: str = Field(default="SWAB", max_length=80)
    sample_count: int | None = Field(default=None, gt=0)
    laboratory: str | None = Field(default=None, max_length=160)
    protocol_reference: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=3000)
    responsible_user_id: uuid.UUID | None = None
    activity_id: uuid.UUID | None = None


class SwabComplete(BaseModel):
    collected_at: datetime
    sample_count: int | None = Field(default=None, gt=0)
    laboratory: str | None = Field(default=None, max_length=160)
    result_reference: str | None = Field(default=None, max_length=180)
    notes: str | None = Field(default=None, max_length=3000)


class WithdrawalCreate(BaseModel):
    withdrawal_type: Literal["PARTIAL", "FINAL"] = "FINAL"
    occurred_at: datetime
    bird_count: int = Field(gt=0)
    average_weight_g: Decimal | None = Field(default=None, gt=0)
    destination: str | None = Field(default=None, max_length=180)
    document_reference: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=3000)


class CloseoutCreate(BaseModel):
    closed_on: date
    notes: str | None = Field(default=None, max_length=5000)
    expected_next_placement: date | None = None


class InterFlockTaskComplete(BaseModel):
    completion_notes: str | None = Field(default=None, max_length=3000)
