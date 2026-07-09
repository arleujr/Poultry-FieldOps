import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import ActionPlan, Notification, Occurrence, TechnicalVisit
from tests.conftest import auth_headers, login


async def test_visit_and_action_plan_workflows(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    occurrence = Occurrence(
        organization_id=seeded["org_a"].id,
        team_id=seeded["team_a"].id,
        farm_id=seeded["farm_a"].id,
        poultry_house_id=seeded["house_a"].id,
        flock_id=seeded["flock_a"].id,
        category="equipment",
        perceived_urgency="ATTENTION",
        status="OPEN",
        description="Fictitious equipment occurrence.",
        source="APP",
        created_by=seeded["worker_a"].id,
    )
    session.add(occurrence)
    await session.commit()

    manager_token = await login(client, "manager-a@example.com")
    manager_headers = auth_headers(manager_token)
    scheduled_for = datetime.now(UTC) + timedelta(days=1)
    visit_response = await client.post(
        "/api/v1/work/visits",
        headers=manager_headers,
        json={
            "farm_id": str(seeded["farm_a"].id),
            "technician_id": str(seeded["technician_a"].id),
            "scheduled_for": scheduled_for.isoformat(),
            "notes": "Verify the reported equipment issue.",
        },
    )
    assert visit_response.status_code == 201, visit_response.text
    visit_id = visit_response.json()["id"]

    plan_response = await client.post(
        "/api/v1/work/action-plans",
        headers=manager_headers,
        json={
            "occurrence_id": str(occurrence.id),
            "title": "Inspect ventilation controller",
            "description": "Review the controller and record findings without changing settings automatically.",
            "responsible_id": str(seeded["technician_a"].id),
            "due_at": scheduled_for.isoformat(),
        },
    )
    assert plan_response.status_code == 201, plan_response.text
    plan_id = plan_response.json()["id"]

    technician_token = await login(client, "technician-a@example.com")
    technician_headers = auth_headers(technician_token)
    update_visit = await client.patch(
        f"/api/v1/work/visits/{visit_id}/status",
        headers=technician_headers,
        json={
            "status": "COMPLETED",
            "reason": "Visit completed and observations recorded.",
            "notes": "No automatic equipment changes were made.",
        },
    )
    assert update_visit.status_code == 200, update_visit.text
    update_plan = await client.patch(
        f"/api/v1/work/action-plans/{plan_id}/status",
        headers=technician_headers,
        json={"status": "COMPLETED", "reason": "Inspection completed."},
    )
    assert update_plan.status_code == 200, update_plan.text

    visit = await session.get(TechnicalVisit, uuid.UUID(visit_id))
    plan = await session.get(ActionPlan, uuid.UUID(plan_id))
    assert visit is not None and visit.status == "COMPLETED"
    assert plan is not None and plan.status == "COMPLETED"
    notifications = list(
        (
            await session.scalars(
                select(Notification).where(
                    Notification.target_user_id == seeded["technician_a"].id,
                    Notification.type.in_(["VISIT_SCHEDULED", "ACTION_PLAN_CREATED"]),
                )
            )
        ).all()
    )
    assert len(notifications) == 2


async def test_other_organization_cannot_schedule_visit_on_foreign_farm(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "admin-b@example.com")
    response = await client.post(
        "/api/v1/work/visits",
        headers=auth_headers(token),
        json={
            "farm_id": str(seeded["farm_a"].id),
            "technician_id": str(seeded["technician_a"].id),
            "scheduled_for": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "notes": "Should not be accepted.",
        },
    )
    assert response.status_code == 404
