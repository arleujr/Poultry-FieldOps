from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.service import extract_intent
from poultry_fieldops.assistant.services import (
    IntentExtractionService,
    OccurrenceSummarizationService,
)
from poultry_fieldops.integrations.language_models import (
    FakeLanguageModelProvider,
    StructuredModelResult,
)
from poultry_fieldops.models import MessageExtraction
from poultry_fieldops.whatsapp.extraction import MessageExtractionService


class StubLanguageModelProvider:
    async def extract(self, text, schema, instruction):
        value = schema.model_validate(
            {
                "intent": "record_mortality",
                "record_date": "2026-07-08",
                "mortality_count": 12,
                "confidence": 0.82,
                "requires_confirmation": True,
                "parser": "language_model",
            }
        )
        return StructuredModelResult(
            value=value,
            provider="stub",
            model="stub-model",
            raw_output=value.model_dump_json(),
            latency_ms=4,
        )


async def test_message_extraction_persists_language_model_metadata(
    session: AsyncSession, seeded: dict[str, object]
) -> None:
    service = MessageExtractionService(StubLanguageModelProvider())
    result = await service.extract(
        session,
        organization_id=seeded["org_a"].id,
        text="houve uma perda de doze aves",
        current_date=date(2026, 7, 8),
    )
    await session.commit()
    stored = await session.scalar(
        select(MessageExtraction).where(MessageExtraction.id == result.record.id)
    )
    assert stored is not None
    assert result.value.mortality_count == 12
    assert stored.provider == "stub"
    assert stored.model == "stub-model"
    assert stored.validated_output["requires_confirmation"] is True


async def test_message_extraction_uses_deterministic_parser_first(
    session: AsyncSession, seeded: dict[str, object]
) -> None:
    service = MessageExtractionService(StubLanguageModelProvider())
    result = await service.extract(
        session,
        organization_id=seeded["org_a"].id,
        text="mortalidade hoje 10 aves",
        current_date=date(2026, 7, 8),
    )
    assert result.value.mortality_count == 10
    assert result.record.provider == "deterministic"
    assert result.record.model is None


async def test_intent_and_occurrence_services_have_safe_fallbacks() -> None:
    provider = FakeLanguageModelProvider()
    intent_service = IntentExtractionService(provider)
    extracted = await intent_service.extract("faça um diagnóstico", date(2026, 7, 8))
    assert extracted.intent == "unknown"

    summary_service = OccurrenceSummarizationService(provider)
    summary = await summary_service.summarize(
        "  Ave encontrada próxima ao bebedouro.  ",
        category="birds",
        perceived_urgency="HIGH",
    )
    assert summary.summary == "Ave encontrada próxima ao bebedouro."
    assert summary.category == "birds"
    assert "tratamento" not in summary.summary.lower()


def test_existing_deterministic_intent_remains_available() -> None:
    extracted = extract_intent("Mostre os alertas críticos.", date(2026, 7, 8))
    assert extracted.intent == "list_critical_alerts"
