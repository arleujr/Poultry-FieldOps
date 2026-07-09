from datetime import date

from httpx import AsyncClient

from .conftest import auth_headers, login


async def test_trends_preserve_missing_values_and_recorded_zero(
    client: AsyncClient, seeded: dict[str, object]
) -> None:
    token = await login(client, "worker-a@example.com")
    headers = auth_headers(token)

    initial = await client.get("/api/v1/analytics/trends?days=7", headers=headers)
    assert initial.status_code == 200
    initial_points = initial.json()["points"]
    assert len(initial_points) == 7
    assert initial_points[-1]["mortality_count"] is None
    assert initial_points[-1]["record_count"] == 0

    flock = seeded["flock_a"]
    response = await client.post(
        "/api/v1/daily-records",
        headers=headers,
        json={
            "flock_id": str(flock.id),
            "poultry_house_id": str(flock.poultry_house_id),
            "record_date": date.today().isoformat(),
            "mortality_count": 0,
            "cull_count": 0,
            "source": "APP",
            "confirmation_status": "CONFIRMED",
            "client_generated_id": "00000000-0000-4000-8000-000000000101",
            "idempotency_key": "analytics-record-zero",
        },
    )
    assert response.status_code == 201, response.text

    updated = await client.get("/api/v1/analytics/trends?days=7", headers=headers)
    assert updated.status_code == 200
    today = updated.json()["points"][-1]
    assert today["date"] == date.today().isoformat()
    assert today["record_count"] == 1
    assert today["mortality_count"] == 0
    assert today["cull_count"] == 0
