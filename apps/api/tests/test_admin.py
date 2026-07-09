import uuid

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import Team, User, UserFarmAssignment
from tests.conftest import auth_headers, login


async def test_admin_lists_only_own_organization(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "admin-a@example.com")
    response = await client.get("/api/v1/admin/users", headers=auth_headers(token))
    assert response.status_code == 200, response.text
    emails = {item["email"] for item in response.json()}
    assert "admin-a@example.com" in emails
    assert "admin-b@example.com" not in emails


async def test_non_admin_cannot_access_administration(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "manager-a@example.com")
    response = await client.get("/api/v1/admin/users", headers=auth_headers(token))
    assert response.status_code == 403


async def test_admin_creates_team_user_and_assignment(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    token = await login(client, "admin-a@example.com")
    headers = auth_headers(token)
    team_response = await client.post(
        "/api/v1/admin/teams",
        headers=headers,
        json={"name": "Field Team"},
    )
    assert team_response.status_code == 201, team_response.text
    team_id = team_response.json()["id"]

    user_response = await client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "full_name": "New Technician",
            "email": "new-technician@example.com",
            "phone": "+5511999988888",
            "password": "StrongDemoPass!2026",
            "team_id": team_id,
            "role_codes": ["TECHNICIAN"],
        },
    )
    assert user_response.status_code == 201, user_response.text
    user_id = user_response.json()["id"]

    assignment_response = await client.post(
        "/api/v1/admin/farm-assignments",
        headers=headers,
        json={
            "user_id": user_id,
            "farm_id": str(seeded["farm_a"].id),
            "scope": "READ_WRITE",
        },
    )
    assert assignment_response.status_code == 201, assignment_response.text
    assert assignment_response.json()["created"] is True

    user = await session.scalar(select(User).where(User.email == "new-technician@example.com"))
    assert user is not None
    team = await session.get(Team, uuid.UUID(team_id))
    assert team is not None
    assignment = await session.scalar(
        select(UserFarmAssignment).where(UserFarmAssignment.user_id == user.id)
    )
    assert assignment is not None
    assert assignment.organization_id == seeded["org_a"].id
