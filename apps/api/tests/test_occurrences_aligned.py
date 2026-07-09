import uuid

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import Occurrence
from tests.conftest import auth_headers, login


async def test_worker_reports_problem_without_selecting_urgency(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    token = await login(client, "worker-a@example.com")
    response = await client.post(
        "/api/v1/occurrences",
        headers=auth_headers(token),
        json={
            "farm_id": str(seeded["farm_a"].id),
            "poultry_house_id": str(seeded["house_a"].id),
            "flock_id": str(seeded["flock_a"].id),
            "category": "birds",
            "description": "As aves estão evacuando muito líquido.",
            "source": "APP",
        },
    )
    assert response.status_code == 201, response.text
    occurrence = await session.scalar(
        select(Occurrence).where(Occurrence.id == uuid.UUID(response.json()["id"]))
    )
    assert occurrence is not None
    assert occurrence.perceived_urgency == "UNCLASSIFIED"
    assert occurrence.status == "AWAITING_TECHNICIAN"


async def test_occurrence_rejects_invalid_category_and_severity_input(
    client: AsyncClient,
    seeded: dict[str, object],
) -> None:
    token = await login(client, "worker-a@example.com")
    invalid_category = await client.post(
        "/api/v1/occurrences",
        headers=auth_headers(token),
        json={
            "farm_id": str(seeded["farm_a"].id),
            "category": "environment",
            "description": "Descrição válida para o teste.",
        },
    )
    assert invalid_category.status_code == 422

    severity_input = await client.post(
        "/api/v1/occurrences",
        headers=auth_headers(token),
        json={
            "farm_id": str(seeded["farm_a"].id),
            "category": "equipment",
            "description": "O equipamento parou de funcionar.",
            "severity": "URGENT",
        },
    )
    assert severity_input.status_code == 422
