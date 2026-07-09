import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class FeedRequestTransition(BaseModel):
    status: Literal["RECEIVED", "UNDER_REVIEW", "CANCELLED"]
    note: str = Field(min_length=2, max_length=2000)


class FeedRequestSchedule(BaseModel):
    scheduled_for: datetime
    quantity_kg: Decimal | None = Field(default=None, gt=0)
    silo_id: uuid.UUID | None = None
    source_reference: str | None = Field(default=None, max_length=160)
    note: str = Field(min_length=2, max_length=2000)


class FeedRequestCancel(BaseModel):
    note: str = Field(min_length=2, max_length=2000)


class FeedDeliveryConfirm(BaseModel):
    delivered_at: datetime
    received_quantity_kg: Decimal = Field(gt=0)
    stock_after_delivery_kg: Decimal | None = Field(default=None, ge=0)
    measurement_method: Literal["ESTIMATED", "MEASURED", "SENSOR"] = "ESTIMATED"
    note: str | None = Field(default=None, max_length=2000)
