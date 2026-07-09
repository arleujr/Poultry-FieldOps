from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

ActivityStatus = Literal["PENDING", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
ActivityPriority = Literal["LOW", "NORMAL", "HIGH", "URGENT"]


class ActivityUpdate(BaseModel):
    status: ActivityStatus | None = None
    due_at: datetime | None = None
    priority: ActivityPriority | None = None
    assigned_to: uuid.UUID | None = None
    reason: str = Field(min_length=3, max_length=1000)
    completion_notes: str | None = Field(default=None, max_length=3000)

    @model_validator(mode="after")
    def require_change(self) -> ActivityUpdate:
        if (
            self.status is None
            and self.due_at is None
            and self.priority is None
            and self.assigned_to is None
        ):
            raise ValueError("Informe ao menos uma alteração para a atividade.")
        if self.status == "COMPLETED" and not self.completion_notes:
            raise ValueError("A conclusão da atividade exige uma observação.")
        return self
