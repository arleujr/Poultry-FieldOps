from datetime import date

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.service import extract_intent
from tests.conftest import auth_headers, login


async def test_assistant_missing_records_query(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "technician-a@example.com")
    response = await client.post(
        "/api/v1/assistant/query",
        headers=auth_headers(token),
        json={"message": "Quais granjas ainda não preencheram hoje?"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["intent"] == "list_missing_daily_records"
    assert len(body["data"]["items"]) == 2


async def test_assistant_unknown_intent_has_safe_fallback(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "technician-a@example.com")
    response = await client.post(
        "/api/v1/assistant/query",
        headers=auth_headers(token),
        json={"message": "faça um diagnóstico veterinário"},
    )
    assert response.status_code == 200
    assert response.json()["intent"] == "unknown"
    assert response.json()["requires_confirmation"] is False


def test_extract_pending_records_wording() -> None:
    extracted = extract_intent("Quais registros estão pendentes hoje?", date(2026, 7, 8))
    assert extracted.intent == "list_missing_daily_records"
    assert extracted.parameters["date"] == "2026-07-08"


async def test_operational_digest_is_non_empty_and_idempotent(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "technician-a@example.com")
    first = await client.post(
        "/api/v1/assistant/digests/MORNING?target_date=2026-07-08",
        headers=auth_headers(token),
    )
    assert first.status_code == 200, first.text
    assert first.json()["created"] is True
    assert first.json()["content"]["metrics"]["active_flocks"] == 2

    second = await client.post(
        "/api/v1/assistant/digests/MORNING?target_date=2026-07-08",
        headers=auth_headers(token),
    )
    assert second.status_code == 200, second.text
    assert second.json()["created"] is False
    assert second.json()["reason"] == "already_created"


async def test_assistant_write_action_requires_explicit_confirmation(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "manager-a@example.com")
    response = await client.post(
        "/api/v1/assistant/actions/confirm",
        headers=auth_headers(token),
        json={
            "intent": "schedule_visit",
            "confirmed": False,
            "reason": "Schedule after reviewing the proposed action.",
            "farm_id": str(seeded["farm_a"].id),
            "technician_id": str(seeded["technician_a"].id),
            "scheduled_for": "2026-07-10T12:00:00Z",
        },
    )
    assert response.status_code == 422


async def test_assistant_confirmed_action_uses_controlled_service(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "manager-a@example.com")
    response = await client.post(
        "/api/v1/assistant/actions/confirm",
        headers=auth_headers(token),
        json={
            "intent": "schedule_visit",
            "confirmed": True,
            "reason": "Visit reviewed and explicitly confirmed.",
            "farm_id": str(seeded["farm_a"].id),
            "technician_id": str(seeded["technician_a"].id),
            "scheduled_for": "2026-07-10T12:00:00Z",
            "notes": "Review the open occurrence.",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["confirmed"] is True
    assert body["intent"] == "schedule_visit"
    assert body["result"]["status"] == "SCHEDULED"


def test_digest_schedule_slots_are_configurable() -> None:
    from datetime import UTC, datetime

    from poultry_fieldops.assistant.digests import due_digest_types
    from poultry_fieldops.config import Settings

    settings = Settings(
        _env_file=None,
        digest_morning_hour=7,
        digest_midday_hour=11,
        digest_evening_hour=17,
        digest_weekly_weekday=2,
    )
    local_now = datetime(2026, 7, 8, 7, 0, tzinfo=UTC)
    assert due_digest_types(local_now, settings) == ["MORNING", "WEEKLY"]


async def test_digest_scheduler_uses_idempotent_outbox_events(
    session: AsyncSession, seeded: dict[str, object]
) -> None:
    from datetime import UTC, datetime

    from sqlalchemy import func, select

    from poultry_fieldops.assistant.digests import schedule_due_digest_events
    from poultry_fieldops.config import Settings
    from poultry_fieldops.models import OutboxEvent

    settings = Settings(
        _env_file=None,
        digest_scheduler_enabled=True,
        digest_morning_hour=8,
        digest_midday_hour=12,
        digest_evening_hour=18,
        digest_weekly_weekday=0,
    )
    now = datetime(2026, 7, 8, 11, 15, tzinfo=UTC)
    first = await schedule_due_digest_events(session, settings=settings, now=now)
    second = await schedule_due_digest_events(session, settings=settings, now=now)
    count = int(
        await session.scalar(
            select(func.count(OutboxEvent.id)).where(
                OutboxEvent.event_type == "operational_digest.generate"
            )
        )
        or 0
    )
    assert first == 5
    assert second == 0
    assert count == 5
