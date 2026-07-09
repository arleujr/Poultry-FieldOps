from __future__ import annotations

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import ScheduledActivity, ScheduledActivityHistory

from .conftest import auth_headers, login


async def _create_activity(
    session: AsyncSession,
    *,
    seeded: dict[str, object],
    title: str,
    assigned_to: object | None,
    due_at: datetime,
    priority: str = "NORMAL",
) -> ScheduledActivity:
    row = ScheduledActivity(
        organization_id=seeded["org_a"].id,
        team_id=seeded["team_a"].id,
        farm_id=seeded["farm_a"].id,
        flock_id=seeded["flock_a"].id,
        activity_type="WEIGHING",
        title=title,
        description="Operational activity",
        due_at=due_at,
        assigned_to=assigned_to.id if assigned_to is not None else None,
        status="PENDING",
        priority=priority,
        execution_role="FARM_WORKER" if assigned_to is seeded["worker_a"] else "TECHNICIAN",
        created_by=seeded["manager_a"].id,
    )
    session.add(row)
    await session.commit()
    return row


async def test_technician_agenda_returns_scoped_summary(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    now = datetime.now(UTC)
    await _create_activity(
        session,
        seeded=seeded,
        title="Pesagem vencida",
        assigned_to=seeded["technician_a"],
        due_at=now - timedelta(days=1),
        priority="URGENT",
    )
    await _create_activity(
        session,
        seeded=seeded,
        title="Pesagem futura",
        assigned_to=seeded["worker_a"],
        due_at=now + timedelta(days=2),
    )

    token = await login(client, "technician-a@example.com")
    response = await client.get(
        "/api/v1/agenda",
        headers=auth_headers(token),
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["summary"]["total"] == 2
    assert payload["summary"]["overdue"] == 1
    assert payload["summary"]["urgent"] == 1
    assert [item["title"] for item in payload["items"]] == [
        "Pesagem vencida",
        "Pesagem futura",
    ]
    assert all(item["farm_name"] == "Farm A" for item in payload["items"])


async def test_farm_worker_only_sees_own_or_unassigned_activities(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    due_at = datetime.now(UTC) + timedelta(days=1)
    await _create_activity(
        session,
        seeded=seeded,
        title="Tarefa do granjeiro",
        assigned_to=seeded["worker_a"],
        due_at=due_at,
    )
    await _create_activity(
        session,
        seeded=seeded,
        title="Tarefa técnica",
        assigned_to=seeded["technician_a"],
        due_at=due_at,
    )
    await _create_activity(
        session,
        seeded=seeded,
        title="Tarefa sem responsável",
        assigned_to=None,
        due_at=due_at,
    )

    token = await login(client, "worker-a@example.com")
    response = await client.get("/api/v1/agenda", headers=auth_headers(token))

    assert response.status_code == 200, response.text
    assert {item["title"] for item in response.json()["items"]} == {
        "Tarefa do granjeiro",
        "Tarefa sem responsável",
    }


async def test_reschedule_activity_creates_traceable_history(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    activity = await _create_activity(
        session,
        seeded=seeded,
        title="Coleta programada",
        assigned_to=seeded["technician_a"],
        due_at=datetime.now(UTC) + timedelta(days=1),
    )
    new_due_at = datetime.now(UTC) + timedelta(days=3)
    token = await login(client, "technician-a@example.com")

    response = await client.patch(
        f"/api/v1/agenda/activities/{activity.id}",
        headers=auth_headers(token),
        json={
            "due_at": new_due_at.isoformat(),
            "priority": "HIGH",
            "reason": "Acesso à granja foi reagendado.",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["priority"] == "HIGH"
    history = await session.scalar(
        select(ScheduledActivityHistory).where(ScheduledActivityHistory.activity_id == activity.id)
    )
    assert history is not None
    assert history.reason == "Acesso à granja foi reagendado."
    assert history.previous_priority == "NORMAL"
    assert history.new_priority == "HIGH"

    history_response = await client.get(
        f"/api/v1/agenda/activities/{activity.id}/history",
        headers=auth_headers(token),
    )
    assert history_response.status_code == 200
    assert history_response.json()[0]["changed_by_name"] == "Technician A"


async def test_farm_worker_can_complete_but_cannot_reschedule(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    activity = await _create_activity(
        session,
        seeded=seeded,
        title="Limpar bebedouros",
        assigned_to=seeded["worker_a"],
        due_at=datetime.now(UTC) + timedelta(days=1),
    )
    token = await login(client, "worker-a@example.com")

    denied = await client.patch(
        f"/api/v1/agenda/activities/{activity.id}",
        headers=auth_headers(token),
        json={
            "due_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
            "reason": "Quero alterar a data.",
        },
    )
    assert denied.status_code == 403

    completed = await client.patch(
        f"/api/v1/agenda/activities/{activity.id}",
        headers=auth_headers(token),
        json={
            "status": "COMPLETED",
            "reason": "Atividade realizada.",
            "completion_notes": "Bebedouros limpos e conferidos.",
        },
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "COMPLETED"


async def test_cross_tenant_activity_is_not_exposed(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    row = ScheduledActivity(
        organization_id=seeded["org_b"].id,
        team_id=seeded["team_b"].id,
        farm_id=seeded["farm_b"].id,
        flock_id=seeded["flock_b"].id,
        activity_type="VISIT",
        title="Other organization activity",
        due_at=datetime.now(UTC) + timedelta(days=1),
        assigned_to=seeded["admin_b"].id,
        status="PENDING",
        priority="URGENT",
        created_by=seeded["admin_b"].id,
    )
    session.add(row)
    await session.commit()

    token = await login(client, "manager-a@example.com")
    response = await client.get("/api/v1/agenda", headers=auth_headers(token))

    assert response.status_code == 200
    assert response.json()["items"] == []


async def test_technician_cannot_assign_activity_to_user_outside_farm_scope(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    activity = await _create_activity(
        session,
        seeded=seeded,
        title="Atividade com responsável",
        assigned_to=seeded["technician_a"],
        due_at=datetime.now(UTC) + timedelta(days=1),
    )
    token = await login(client, "technician-a@example.com")

    response = await client.patch(
        f"/api/v1/agenda/activities/{activity.id}",
        headers=auth_headers(token),
        json={
            "assigned_to": str(seeded["manager_a"].id),
            "reason": "Tentativa de atribuição fora do escopo da granja.",
        },
    )

    assert response.status_code == 403
