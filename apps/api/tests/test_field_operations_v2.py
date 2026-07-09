import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import (
    FeedType,
    Flock,
    InterFlockTask,
    PoultryHouse,
    ScheduledActivity,
    Silo,
)
from tests.conftest import auth_headers, login


async def test_create_flock_passport_and_schedule(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    technician_token = await login(client, "technician-a@example.com")
    farm = seeded["farm_a"]
    technician = seeded["technician_a"]
    house = PoultryHouse(
        organization_id=farm.organization_id,
        farm_id=farm.id,
        name="Aviário 3",
        capacity=30000,
        created_by=technician.id,
    )
    session.add(house)
    await session.commit()

    response = await client.post(
        "/api/v1/field/flocks",
        headers=auth_headers(technician_token),
        json={
            "poultry_house_id": str(house.id),
            "code": "A-003",
            "sex": "MIXED",
            "genetic_line": "Cobb 500",
            "placed_at": date.today().isoformat(),
            "placement_time": "06:30:00",
            "hatch_date": date.today().isoformat(),
            "expected_withdrawal_date": (date.today() + timedelta(days=42)).isoformat(),
            "initial_bird_count": 30000,
            "received_bird_count": 30020,
            "initial_average_weight_g": "43.5",
            "breeder_farm": "Matrizeiro Demo",
            "breeder_flock": "M-2026-21",
            "hatchery": "Incubatório Demo",
            "transport_mortality": 20,
            "litter_type": "Maravalha",
            "litter_condition": "Nova",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["code"] == "A-003"
    assert body["scheduled_activities"] >= 1

    detail = await client.get(
        f"/api/v1/field/flocks/{body['id']}",
        headers=auth_headers(technician_token),
    )
    assert detail.status_code == 200
    assert detail.json()["genetic_line"] == "Cobb 500"
    assert detail.json()["breeder_flock"] == "M-2026-21"
    assert detail.json()["metrics"]["estimated_live_birds"] == 30000

    duplicate = await client.post(
        "/api/v1/field/flocks",
        headers=auth_headers(technician_token),
        json={
            "poultry_house_id": str(house.id),
            "code": "A-004",
            "placed_at": date.today().isoformat(),
            "initial_bird_count": 30000,
        },
    )
    assert duplicate.status_code == 409


async def test_weight_measurements_recalculate_gpd(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    worker_token = await login(client, "worker-a@example.com")
    technician_token = await login(client, "technician-a@example.com")
    flock: Flock = seeded["flock_a"]
    flock.initial_average_weight_g = Decimal("42")
    await session.commit()

    first_date = flock.placed_at + timedelta(days=7)
    first = await client.post(
        f"/api/v1/field/flocks/{flock.id}/weights",
        headers=auth_headers(worker_token),
        json={
            "measurement_date": first_date.isoformat(),
            "average_weight_g": "200",
            "sample_size": 100,
            "method": "Amostra manual",
        },
    )
    assert first.status_code == 201, first.text
    second_date = flock.placed_at + timedelta(days=10)
    second = await client.post(
        f"/api/v1/field/flocks/{flock.id}/weights",
        headers=auth_headers(worker_token),
        json={
            "measurement_date": second_date.isoformat(),
            "average_weight_g": "320",
            "sample_size": 100,
        },
    )
    assert second.status_code == 201
    metrics = second.json()["metrics"]
    assert metrics["latest_weight_g"] == "320.00"
    assert metrics["interval_gpd_g_day"] == "40.00"
    assert metrics["accumulated_gpd_g_day"] == "27.80"

    denied = await client.post(
        f"/api/v1/field/flocks/{flock.id}/weights",
        headers=auth_headers(technician_token),
        json={
            "measurement_date": (second_date + timedelta(days=1)).isoformat(),
            "average_weight_g": "350",
            "sample_size": 100,
        },
    )
    assert denied.status_code == 403


async def test_feed_delivery_stock_and_request_workflow(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    worker_token = await login(client, "worker-a@example.com")
    technician_token = await login(client, "technician-a@example.com")
    flock: Flock = seeded["flock_a"]
    farm = seeded["farm_a"]
    house = seeded["house_a"]
    worker = seeded["worker_a"]
    feed_type = FeedType(
        organization_id=flock.organization_id,
        name="Inicial",
        code="INITIAL",
        created_by=worker.id,
    )
    silo = Silo(
        organization_id=flock.organization_id,
        farm_id=farm.id,
        poultry_house_id=house.id,
        name="Silo 1",
        capacity_kg=Decimal("12000"),
        created_by=worker.id,
    )
    session.add_all([feed_type, silo])
    await session.commit()

    delivery = await client.post(
        f"/api/v1/field/flocks/{flock.id}/feed/deliveries",
        headers=auth_headers(worker_token),
        json={
            "silo_id": str(silo.id),
            "feed_type_id": str(feed_type.id),
            "quantity_kg": "6000",
            "delivered_at": datetime.now(UTC).isoformat(),
            "document_reference": "NF-DEMO-001",
        },
    )
    assert delivery.status_code == 201, delivery.text

    stock = await client.post(
        f"/api/v1/field/flocks/{flock.id}/feed/stock",
        headers=auth_headers(worker_token),
        json={
            "silo_id": str(silo.id),
            "feed_type_id": str(feed_type.id),
            "quantity_kg": "1500",
            "measured_at": datetime.now(UTC).isoformat(),
            "measurement_method": "ESTIMATED_KG",
        },
    )
    assert stock.status_code == 201
    assert stock.json()["metrics"]["feed_stock_data_quality"] == "ESTIMATED"

    layer_stock = await client.post(
        f"/api/v1/field/flocks/{flock.id}/feed/stock",
        headers=auth_headers(worker_token),
        json={
            "silo_id": str(silo.id),
            "feed_type_id": str(feed_type.id),
            "level_index": 4,
            "measured_at": datetime.now(UTC).isoformat(),
            "measurement_method": "VISUAL_LAYER",
        },
    )
    assert layer_stock.status_code == 201, layer_stock.text
    assert layer_stock.json()["metrics"]["feed_stock_kg"] == "6000.000"
    assert layer_stock.json()["metrics"]["feed_stock_level_index"] == 4
    assert layer_stock.json()["metrics"]["feed_stock_fill_percentage"] == "50.00"

    request_payload = {
        "silo_id": str(silo.id),
        "feed_type_id": str(feed_type.id),
        "requested_quantity_kg": "5000",
        "current_stock_kg": "1500",
        "desired_delivery_date": (date.today() + timedelta(days=2)).isoformat(),
        "urgency": "ATTENTION",
    }
    denied_request = await client.post(
        f"/api/v1/field/flocks/{flock.id}/feed/requests",
        headers=auth_headers(worker_token),
        json=request_payload,
    )
    assert denied_request.status_code == 403
    request = await client.post(
        f"/api/v1/field/flocks/{flock.id}/feed/requests",
        headers=auth_headers(technician_token),
        json=request_payload,
    )
    assert request.status_code == 201
    update = await client.patch(
        f"/api/v1/field/feed/requests/{request.json()['id']}",
        headers=auth_headers(technician_token),
        json={"status": "UNDER_REVIEW", "note": "Conferir programação de entrega."},
    )
    assert update.status_code == 200
    assert update.json()["status"] == "UNDER_REVIEW"


async def test_necropsy_and_swab_complete_scheduled_activities(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    token = await login(client, "technician-a@example.com")
    flock: Flock = seeded["flock_a"]
    farm = seeded["farm_a"]
    technician = seeded["technician_a"]
    necropsy_activity = ScheduledActivity(
        organization_id=flock.organization_id,
        team_id=farm.team_id,
        farm_id=farm.id,
        flock_id=flock.id,
        activity_type="NECROPSY",
        title="Necropsia programada",
        due_at=datetime.now(UTC),
        assigned_to=technician.id,
        created_by=technician.id,
    )
    swab_activity = ScheduledActivity(
        organization_id=flock.organization_id,
        team_id=farm.team_id,
        farm_id=farm.id,
        flock_id=flock.id,
        activity_type="SWAB",
        title="Coleta programada",
        due_at=datetime.now(UTC),
        assigned_to=technician.id,
        created_by=technician.id,
    )
    session.add_all([necropsy_activity, swab_activity])
    await session.commit()

    necropsy = await client.post(
        f"/api/v1/field/flocks/{flock.id}/necropsies",
        headers=auth_headers(token),
        json={
            "occurred_at": datetime.now(UTC).isoformat(),
            "reason": "SCHEDULED",
            "birds_evaluated": 5,
            "activity_id": str(necropsy_activity.id),
            "technical_conclusion": "Registro técnico demonstrativo.",
            "findings": [
                {
                    "category": "Sistema respiratório",
                    "description": "Sem alteração relevante",
                    "severity": "MILD",
                }
            ],
        },
    )
    assert necropsy.status_code == 201, necropsy.text

    swab = await client.post(
        f"/api/v1/field/flocks/{flock.id}/swabs",
        headers=auth_headers(token),
        json={
            "scheduled_for": datetime.now(UTC).isoformat(),
            "activity_id": str(swab_activity.id),
            "protocol_reference": "PROTOCOLO-DEMO",
        },
    )
    assert swab.status_code == 201
    complete = await client.post(
        f"/api/v1/field/swabs/{swab.json()['id']}/complete",
        headers=auth_headers(token),
        json={
            "collected_at": datetime.now(UTC).isoformat(),
            "sample_count": 10,
            "laboratory": "Laboratório Demo",
        },
    )
    assert complete.status_code == 200
    await session.refresh(necropsy_activity)
    await session.refresh(swab_activity)
    assert necropsy_activity.status == "COMPLETED"
    assert swab_activity.status == "COMPLETED"


async def test_closeout_creates_inter_flock_checklist(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    token = await login(client, "technician-a@example.com")
    flock: Flock = seeded["flock_a"]
    withdrawal = await client.post(
        f"/api/v1/field/flocks/{flock.id}/withdrawals",
        headers=auth_headers(token),
        json={
            "withdrawal_type": "FINAL",
            "occurred_at": datetime.now(UTC).isoformat(),
            "bird_count": 900,
            "destination": "Abatedouro Demo",
        },
    )
    assert withdrawal.status_code == 201, withdrawal.text
    closeout = await client.post(
        f"/api/v1/field/flocks/{flock.id}/closeout",
        headers=auth_headers(token),
        json={
            "closed_on": date.today().isoformat(),
            "expected_next_placement": (date.today() + timedelta(days=14)).isoformat(),
        },
    )
    assert closeout.status_code == 201, closeout.text
    tasks = list(
        (
            await session.scalars(
                select(InterFlockTask).where(
                    InterFlockTask.inter_flock_period_id
                    == uuid.UUID(closeout.json()["inter_flock_period_id"])
                )
            )
        ).all()
    )
    assert len(tasks) >= 10
