from datetime import date

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import AuditLog, DailyRecord, InboundMessage, MessageExtraction
from tests.conftest import auth_headers, login


async def simulate(
    client: AsyncClient,
    token: str,
    sender_phone: str,
    text: str,
    message_id: str,
):
    return await client.post(
        "/api/v1/integrations/whatsapp/simulate",
        headers=auth_headers(token),
        json={
            "sender_phone": sender_phone,
            "text": text,
            "provider_message_id": message_id,
        },
    )


async def test_whatsapp_confirmation_creates_record(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    token = await login(client, "technician-a@example.com")
    worker = seeded["worker_a"]
    first = await simulate(
        client,
        token,
        worker.phone,
        "mortalidade galpão 2: 15",
        "wa-test-1",
    )
    assert first.status_code == 200, first.text
    assert "Confirma o registro" in first.json()["response"]
    second = await simulate(client, token, worker.phone, "confirmar", "wa-test-2")
    assert second.status_code == 200, second.text
    assert second.json()["response"] == "Registro confirmado e salvo."
    record = await session.scalar(
        select(DailyRecord).where(
            DailyRecord.flock_id == seeded["flock_a2"].id,
            DailyRecord.record_date == date.today(),
        )
    )
    assert record is not None
    assert record.mortality_count == 15
    assert record.source == "WHATSAPP"
    inbound = await session.scalar(
        select(InboundMessage).where(InboundMessage.provider_message_id == "wa-test-1")
    )
    assert inbound is not None
    assert inbound.extraction_id is not None
    extraction = await session.get(MessageExtraction, inbound.extraction_id)
    assert extraction is not None
    assert extraction.confirmed_by == worker.id
    assert extraction.confirmed_at is not None


async def test_unknown_phone_is_rejected(client: AsyncClient, seeded: dict[str, object]) -> None:
    token = await login(client, "technician-a@example.com")
    response = await simulate(
        client,
        token,
        "+5511000000000",
        "mortalidade hoje 10 aves",
        "wa-unknown",
    )
    assert response.status_code == 200
    assert response.json()["response"] == "Telefone não cadastrado."


async def test_provider_message_id_is_idempotent(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    token = await login(client, "technician-a@example.com")
    worker = seeded["worker_a"]
    first = await simulate(client, token, worker.phone, "mortalidade galpão 1: 10", "wa-duplicate")
    second = await simulate(client, token, worker.phone, "mortalidade galpão 1: 10", "wa-duplicate")
    assert first.status_code == 200
    assert second.status_code == 200
    count = int(
        await session.scalar(
            select(func.count(InboundMessage.id)).where(
                InboundMessage.provider_message_id == "wa-duplicate"
            )
        )
        or 0
    )
    assert count == 1


async def test_whatsapp_uses_operational_assistant_query_handlers(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    token = await login(client, "technician-a@example.com")
    technician = seeded["technician_a"]
    response = await simulate(
        client,
        token,
        technician.phone,
        "O que aconteceu hoje?",
        "wa-assistant-summary",
    )
    assert response.status_code == 200, response.text
    assert "Resumo de" in response.json()["response"]
    assert "lotes enviaram registro" in response.json()["response"]

    audit = await session.scalar(
        select(AuditLog).where(
            AuditLog.actor_user_id == technician.id,
            AuditLog.action == "assistant.queried",
            AuditLog.source == "WHATSAPP",
        )
    )
    assert audit is not None
    assert audit.after is not None
    assert audit.after["intent"] == "get_daily_summary"
