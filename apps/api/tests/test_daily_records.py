import uuid
from datetime import date

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import AuditLog, DailyRecordRevision
from tests.conftest import auth_headers, login


def record_payload(seeded: dict[str, object], **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "flock_id": str(seeded["flock_a"].id),
        "poultry_house_id": str(seeded["house_a"].id),
        "record_date": date.today().isoformat(),
        "mortality_count": 10,
        "cull_count": 2,
        "source": "APP",
        "confirmation_status": "CONFIRMED",
        "client_generated_id": str(uuid.uuid4()),
        "idempotency_key": f"offline-{uuid.uuid4()}",
    }
    payload.update(overrides)
    return payload


async def test_offline_idempotency_prevents_duplicate(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "worker-a@example.com")
    payload = record_payload(seeded)
    first = await client.post("/api/v1/daily-records", headers=auth_headers(token), json=payload)
    second = await client.post("/api/v1/daily-records", headers=auth_headers(token), json=payload)
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["estimated_live_birds"] == 988


async def test_second_confirmed_record_same_day_is_rejected(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "worker-a@example.com")
    first = await client.post(
        "/api/v1/daily-records",
        headers=auth_headers(token),
        json=record_payload(seeded),
    )
    assert first.status_code == 201
    second = await client.post(
        "/api/v1/daily-records",
        headers=auth_headers(token),
        json=record_payload(seeded),
    )
    assert second.status_code == 409


async def test_correction_is_audited(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    worker_token = await login(client, "worker-a@example.com")
    created = await client.post(
        "/api/v1/daily-records",
        headers=auth_headers(worker_token),
        json=record_payload(seeded),
    )
    record_id = created.json()["id"]
    technician_token = await login(client, "technician-a@example.com")
    corrected = await client.patch(
        f"/api/v1/daily-records/{record_id}/corrections",
        headers=auth_headers(technician_token),
        json={
            "changes": {"mortality_count": 12},
            "reason": "Contagem revisada em campo",
            "source": "APP",
        },
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["mortality_count"] == 12
    revision = await session.scalar(
        select(DailyRecordRevision).where(
            DailyRecordRevision.daily_record_id == uuid.UUID(record_id)
        )
    )
    audit = await session.scalar(
        select(AuditLog).where(
            AuditLog.entity_id == uuid.UUID(record_id),
            AuditLog.action == "daily_record.corrected",
        )
    )
    assert revision is not None
    assert revision.previous_value == 10
    assert revision.new_value == 12
    assert audit is not None


async def test_other_organization_flock_is_not_accessible(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "worker-a@example.com")
    response = await client.post(
        "/api/v1/daily-records",
        headers=auth_headers(token),
        json=record_payload(
            seeded,
            flock_id=str(seeded["flock_b"].id),
            poultry_house_id=str(seeded["house_b"].id),
        ),
    )
    assert response.status_code in {403, 404}


async def test_daily_record_accepts_explicit_zero_and_derives_age(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "worker-a@example.com")
    response = await client.post(
        "/api/v1/daily-records",
        headers=auth_headers(token),
        json=record_payload(seeded, mortality_count=0, cull_count=0),
    )
    assert response.status_code == 201, response.text
    assert response.json()["mortality_count"] == 0
    assert response.json()["cull_count"] == 0
    assert response.json()["bird_age_days"] == 10
    assert response.json()["estimated_live_birds"] == 1000


async def test_technician_cannot_submit_routine_daily_record(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "technician-a@example.com")
    response = await client.post(
        "/api/v1/daily-records",
        headers=auth_headers(token),
        json=record_payload(seeded),
    )
    assert response.status_code == 403
