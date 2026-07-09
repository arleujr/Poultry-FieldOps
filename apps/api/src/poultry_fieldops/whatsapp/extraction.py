from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.integrations.language_models import LanguageModelProvider
from poultry_fieldops.models import MessageExtraction
from poultry_fieldops.whatsapp.parser import MessageExtractionResult, parse_operational_message


@dataclass(frozen=True, slots=True)
class PersistedMessageExtraction:
    value: MessageExtractionResult
    record: MessageExtraction


class MessageExtractionService:
    PROMPT_VERSION = "whatsapp-operational-v1"
    SCHEMA_VERSION = "message-extraction-v1"

    def __init__(self, provider: LanguageModelProvider) -> None:
        self.provider = provider

    async def extract(
        self,
        session: AsyncSession,
        *,
        organization_id: uuid.UUID,
        text: str,
        current_date: date,
    ) -> PersistedMessageExtraction:
        started = time.perf_counter()
        deterministic = parse_operational_message(text, current_date)
        provider_name = "deterministic"
        model: str | None = None
        raw_output = deterministic.model_dump_json()
        error: str | None = None
        value = deterministic
        latency_ms = round((time.perf_counter() - started) * 1000)

        if deterministic.intent == "unknown":
            model_result = await self.provider.extract(
                text,
                MessageExtractionResult,
                (
                    f"Interpret operational poultry field messages. The current local date is "
                    f"{current_date.isoformat()}. Allowed intents are record_mortality, record_culls, "
                    "record_feed_stock, record_feed_delivery, request_feed, "
                    "record_weight, start_occurrence_report, and unknown. "
                    "Ambiguous or data-changing messages must require confirmation."
                ),
            )
            if model_result is not None:
                value = model_result.value.model_copy(
                    update={"requires_confirmation": True, "parser": "language_model"}
                )
                provider_name = model_result.provider
                model = model_result.model
                raw_output = model_result.raw_output
                latency_ms = model_result.latency_ms
            else:
                error = "language_model_unavailable_or_invalid"

        record = MessageExtraction(
            organization_id=organization_id,
            provider=provider_name,
            model=model,
            prompt_version=self.PROMPT_VERSION,
            schema_version=self.SCHEMA_VERSION,
            confidence=Decimal(str(value.confidence)),
            raw_input=text,
            raw_output=raw_output,
            validated_output=value.model_dump(mode="json"),
            latency_ms=latency_ms,
            error=error,
        )
        session.add(record)
        await session.flush()
        return PersistedMessageExtraction(value=value, record=record)
