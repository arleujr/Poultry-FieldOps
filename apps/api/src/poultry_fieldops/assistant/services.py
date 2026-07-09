from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Literal, cast

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.service import AssistantIntent, daily_summary, extract_intent
from poultry_fieldops.context import AuthContext
from poultry_fieldops.integrations.language_models import LanguageModelProvider
from poultry_fieldops.models import OperationalDigest

AllowedIntent = Literal[
    "get_daily_summary",
    "list_missing_daily_records",
    "list_open_alerts",
    "list_critical_alerts",
    "list_open_occurrences",
    "get_farm_status",
    "get_house_status",
    "get_flock_status",
    "get_mortality_summary",
    "get_feed_stock_status",
    "get_feed_demand_forecast",
    "get_pending_visits",
    "get_unanswered_help_requests",
    "acknowledge_alert",
    "request_more_information",
    "create_task",
    "schedule_visit",
    "get_last_daily_record",
    "get_daily_record_status",
    "get_occurrence_status",
    "start_daily_record",
    "start_occurrence_report",
    "unknown",
]


class AssistantIntentSchema(BaseModel):
    intent: AllowedIntent
    parameters: dict[str, object] = Field(default_factory=dict)
    confidence: float = Field(ge=0, le=1)


OccurrenceCategory = Literal["birds", "feed", "equipment", "other"]
OccurrenceUrgency = Literal["INFO", "ATTENTION", "HIGH", "CRITICAL"]


class OccurrenceSummarySchema(BaseModel):
    summary: str = Field(min_length=1, max_length=1000)
    category: OccurrenceCategory
    perceived_urgency: OccurrenceUrgency
    follow_up_questions: list[str] = Field(default_factory=list, max_length=4)
    confidence: float = Field(ge=0, le=1)


class IntentExtractionService:
    def __init__(self, provider: LanguageModelProvider) -> None:
        self.provider = provider

    async def extract(self, message: str, today: date) -> AssistantIntent:
        deterministic = extract_intent(message, today)
        if deterministic.intent != "unknown":
            return deterministic
        model_result = await self.provider.extract(
            message,
            AssistantIntentSchema,
            (
                f"Map the message to one controlled operational intent. The current local date is "
                f"{today.isoformat()}. Do not produce SQL. Do not answer veterinary or nutritional "
                "questions. Use unknown when the request cannot be represented safely."
            ),
        )
        if model_result is None:
            return deterministic
        value = model_result.value
        return AssistantIntent(
            intent=value.intent,
            parameters=value.parameters,
            confidence=value.confidence,
        )


class OccurrenceSummarizationService:
    def __init__(self, provider: LanguageModelProvider) -> None:
        self.provider = provider

    async def summarize(
        self,
        text: str,
        *,
        category: str = "other",
        perceived_urgency: str = "ATTENTION",
    ) -> OccurrenceSummarySchema:
        model_result = await self.provider.extract(
            text,
            OccurrenceSummarySchema,
            (
                "Summarize an operational occurrence without diagnosing disease, prescribing treatment, "
                "or adding facts. Preserve uncertainty and suggest only information-gathering questions."
            ),
        )
        if model_result is not None:
            return model_result.value
        valid_categories = {"birds", "feed", "equipment", "other"}
        safe_category = cast(
            OccurrenceCategory, category if category in valid_categories else "other"
        )
        valid_urgencies = {"INFO", "ATTENTION", "HIGH", "CRITICAL"}
        safe_urgency = cast(
            OccurrenceUrgency,
            perceived_urgency if perceived_urgency in valid_urgencies else "ATTENTION",
        )
        compact = " ".join(text.split())
        return OccurrenceSummarySchema(
            summary=compact[:1000] or "Conteúdo de áudio disponível para revisão manual.",
            category=safe_category,
            perceived_urgency=safe_urgency,
            follow_up_questions=[],
            confidence=1.0 if compact else 0.0,
        )


class OperationalDigestService:
    async def generate(
        self,
        session: AsyncSession,
        *,
        context: AuthContext,
        digest_type: Literal["MORNING", "MIDDAY", "EVENING", "WEEKLY"],
        target_date: date,
    ) -> OperationalDigest | None:
        summary_text, data = await daily_summary(
            session,
            context,
            {"date": target_date.isoformat()},
        )
        relevant_total = sum(
            value if isinstance(value := data.get(key, 0), int) else 0
            for key in (
                "active_flocks",
                "received_records",
                "pending_records",
                "open_alerts",
                "open_occurrences",
            )
        )
        if relevant_total == 0:
            return None
        if digest_type == "WEEKLY":
            period_start_date = target_date - timedelta(days=6)
        else:
            period_start_date = target_date
        digest = OperationalDigest(
            organization_id=context.organization_id,
            target_user_id=context.user_id,
            digest_type=digest_type,
            period_start=datetime.combine(period_start_date, time.min, tzinfo=UTC),
            period_end=datetime.combine(target_date, time.max, tzinfo=UTC),
            content={"text": summary_text, "metrics": data},
        )
        session.add(digest)
        await session.flush()
        return digest
