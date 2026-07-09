import os
import uuid
from collections.abc import AsyncIterator
from datetime import date, timedelta

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["ENVIRONMENT"] = "test"
os.environ["STORAGE_PROVIDER"] = "local"
os.environ["WHATSAPP_PROVIDER"] = "fake"
os.environ["PUSH_PROVIDER"] = "fake"
os.environ["SECRET_KEY"] = "test-secret-key-with-at-least-twenty-four-characters"

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.database import Base, SessionLocal, engine
from poultry_fieldops.main import app
from poultry_fieldops.models import (
    Farm,
    Flock,
    Organization,
    PoultryHouse,
    Role,
    Team,
    User,
    UserFarmAssignment,
    UserRole,
)
from poultry_fieldops.security import hash_password

TEST_PASSWORD = "TestPass123!"
TEST_PASSWORD_HASH = hash_password(TEST_PASSWORD)


@pytest.fixture(scope="session", autouse=True)
async def dispose_database_engine() -> AsyncIterator[None]:
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
async def reset_database() -> AsyncIterator[None]:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as value:
        yield value


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as value:
        yield value


@pytest.fixture
async def seeded(session: AsyncSession) -> dict[str, object]:
    org_a = Organization(name="Organization A", slug="org-a")
    org_b = Organization(name="Organization B", slug="org-b")
    session.add_all([org_a, org_b])
    await session.flush()
    team_a = Team(organization_id=org_a.id, name="Team A")
    team_b = Team(organization_id=org_b.id, name="Team B")
    session.add_all([team_a, team_b])
    roles: dict[str, Role] = {}
    for code in [
        "ADMIN",
        "MANAGER",
        "TECHNICIAN",
        "FARM_WORKER",
    ]:
        role = Role(code=code, name=code, permissions=[])
        session.add(role)
        roles[code] = role
    await session.flush()
    session.add(team_b)
    await session.flush()

    worker_a = User(
        organization_id=org_a.id,
        team_id=team_a.id,
        full_name="Worker A",
        email="worker-a@example.com",
        phone="+5511999991001",
        password_hash=TEST_PASSWORD_HASH,
    )
    technician_a = User(
        organization_id=org_a.id,
        team_id=team_a.id,
        full_name="Technician A",
        email="technician-a@example.com",
        phone="+5511999991002",
        password_hash=TEST_PASSWORD_HASH,
    )
    admin_a = User(
        organization_id=org_a.id,
        team_id=team_a.id,
        full_name="Admin A",
        email="admin-a@example.com",
        phone="+5511999991000",
        password_hash=TEST_PASSWORD_HASH,
    )
    manager_a = User(
        organization_id=org_a.id,
        team_id=team_a.id,
        full_name="Manager A",
        email="manager-a@example.com",
        phone="+5511999991003",
        password_hash=TEST_PASSWORD_HASH,
    )
    admin_b = User(
        organization_id=org_b.id,
        team_id=team_b.id,
        full_name="Admin B",
        email="admin-b@example.com",
        phone="+5511999992001",
        password_hash=TEST_PASSWORD_HASH,
    )
    session.add_all([admin_a, worker_a, technician_a, manager_a, admin_b])
    await session.flush()
    for user, code in [
        (admin_a, "ADMIN"),
        (worker_a, "FARM_WORKER"),
        (technician_a, "TECHNICIAN"),
        (manager_a, "MANAGER"),
        (admin_b, "ADMIN"),
    ]:
        session.add(
            UserRole(organization_id=user.organization_id, user_id=user.id, role_id=roles[code].id)
        )

    farm_a = Farm(
        organization_id=org_a.id, team_id=team_a.id, name="Farm A", created_by=manager_a.id
    )
    farm_b = Farm(organization_id=org_b.id, team_id=team_b.id, name="Farm B", created_by=admin_b.id)
    session.add_all([farm_a, farm_b])
    await session.flush()
    house_a = PoultryHouse(
        organization_id=org_a.id,
        farm_id=farm_a.id,
        name="Aviário 1",
        capacity=1000,
        created_by=manager_a.id,
    )
    house_a2 = PoultryHouse(
        organization_id=org_a.id,
        farm_id=farm_a.id,
        name="Aviário 2",
        capacity=1000,
        created_by=manager_a.id,
    )
    house_b = PoultryHouse(
        organization_id=org_b.id,
        farm_id=farm_b.id,
        name="Aviário B",
        capacity=1000,
        created_by=admin_b.id,
    )
    session.add_all([house_a, house_a2, house_b])
    await session.flush()
    flock_a = Flock(
        organization_id=org_a.id,
        poultry_house_id=house_a.id,
        code="A-001",
        placed_at=date.today() - timedelta(days=10),
        initial_bird_count=1000,
        created_by=manager_a.id,
    )
    flock_a2 = Flock(
        organization_id=org_a.id,
        poultry_house_id=house_a2.id,
        code="A-002",
        placed_at=date.today() - timedelta(days=8),
        initial_bird_count=900,
        created_by=manager_a.id,
    )
    flock_b = Flock(
        organization_id=org_b.id,
        poultry_house_id=house_b.id,
        code="B-001",
        placed_at=date.today() - timedelta(days=10),
        initial_bird_count=1000,
        created_by=admin_b.id,
    )
    session.add_all([flock_a, flock_a2, flock_b])
    await session.flush()
    for user in [worker_a, technician_a]:
        session.add(
            UserFarmAssignment(
                organization_id=org_a.id,
                user_id=user.id,
                farm_id=farm_a.id,
                scope="READ_WRITE",
            )
        )
    await session.commit()
    return {
        "org_a": org_a,
        "org_b": org_b,
        "team_a": team_a,
        "team_b": team_b,
        "admin_a": admin_a,
        "worker_a": worker_a,
        "technician_a": technician_a,
        "manager_a": manager_a,
        "admin_b": admin_b,
        "farm_a": farm_a,
        "farm_b": farm_b,
        "house_a": house_a,
        "house_a2": house_a2,
        "house_b": house_b,
        "flock_a": flock_a,
        "flock_a2": flock_a2,
        "flock_b": flock_b,
        "roles": roles,
    }


async def login(client: AsyncClient, email: str) -> str:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Correlation-ID": str(uuid.uuid4())}
