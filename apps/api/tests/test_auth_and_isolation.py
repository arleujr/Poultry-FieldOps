from httpx import AsyncClient

from tests.conftest import auth_headers, login


async def test_login_and_profile(client: AsyncClient, seeded: dict[str, object]) -> None:
    token = await login(client, "worker-a@example.com")
    response = await client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert response.status_code == 200
    assert response.json()["roles"] == ["FARM_WORKER"]


async def test_tenant_isolation_for_flocks(client: AsyncClient, seeded: dict[str, object]) -> None:
    token = await login(client, "worker-a@example.com")
    response = await client.get("/api/v1/operations/flocks", headers=auth_headers(token))
    assert response.status_code == 200
    codes = {item["code"] for item in response.json()}
    assert codes == {"A-001", "A-002"}
    assert "B-001" not in codes


async def test_worker_cannot_create_farm(client: AsyncClient, seeded: dict[str, object]) -> None:
    token = await login(client, "worker-a@example.com")
    response = await client.post(
        "/api/v1/operations/farms",
        headers=auth_headers(token),
        json={"team_id": str(seeded["team_a"].id), "name": "Unauthorized Farm"},
    )
    assert response.status_code == 403
