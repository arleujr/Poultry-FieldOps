import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import (
    FeedDelivery,
    FeedDeliveryStatusHistory,
    FeedRequest,
    FeedRequestStatusHistory,
    FeedStockSnapshot,
    FeedType,
    Silo,
)
from tests.conftest import auth_headers, login


async def create_feed_context(
    session: AsyncSession,
    seeded: dict[str, object],
    *,
    status: str = "SUBMITTED",
    urgency: str = "URGENT",
    desired_offset_days: int = 1,
) -> tuple[FeedType, Silo, FeedRequest]:
    farm = seeded["farm_a"]
    flock = seeded["flock_a"]
    worker = seeded["worker_a"]
    suffix = uuid.uuid4().hex[:8]
    feed_type = FeedType(
        organization_id=farm.organization_id,
        name=f"Ração crescimento {suffix}",
        code=f"GROWER-{suffix}",
        created_by=seeded["admin_a"].id,
    )
    session.add(feed_type)
    await session.flush()
    silo = Silo(
        organization_id=farm.organization_id,
        farm_id=farm.id,
        poultry_house_id=seeded["house_a"].id,
        name=f"Silo principal {suffix}",
        capacity_kg=Decimal("12000"),
        created_by=seeded["technician_a"].id,
    )
    session.add(silo)
    await session.flush()
    request = FeedRequest(
        organization_id=farm.organization_id,
        farm_id=farm.id,
        flock_id=flock.id,
        silo_id=silo.id,
        feed_type_id=feed_type.id,
        requested_quantity_kg=Decimal("5000"),
        current_stock_kg=Decimal("900"),
        desired_delivery_date=date.today() + timedelta(days=desired_offset_days),
        urgency=urgency,
        reason="Estoque abaixo do limite operacional.",
        status=status,
        requested_by=worker.id,
    )
    session.add(request)
    await session.flush()
    session.add(
        FeedRequestStatusHistory(
            organization_id=farm.organization_id,
            feed_request_id=request.id,
            previous_status=None,
            new_status=status,
            note=request.reason,
            created_by=worker.id,
        )
    )
    session.add(
        FeedStockSnapshot(
            organization_id=farm.organization_id,
            farm_id=farm.id,
            flock_id=flock.id,
            silo_id=silo.id,
            feed_type_id=feed_type.id,
            quantity_kg=Decimal("900"),
            measured_at=datetime.now(UTC) - timedelta(hours=60),
            measurement_method="ESTIMATED",
            data_quality="ESTIMATED",
            source="APP",
            created_by=worker.id,
        )
    )
    await session.commit()
    return feed_type, silo, request


async def test_feed_center_prioritizes_urgent_overdue_and_low_stock(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    _feed_type, _silo, request = await create_feed_context(
        session,
        seeded,
        desired_offset_days=-1,
    )
    token = await login(client, "technician-a@example.com")

    response = await client.get("/api/v1/feed-center", headers=auth_headers(token))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["summary"]["open_requests"] == 1
    assert body["summary"]["urgent_requests"] == 1
    assert body["summary"]["overdue_requests"] == 1
    assert body["summary"]["low_stock"] == 1
    assert body["summary"]["stale_stock"] == 1
    assert body["requests"][0]["id"] == str(request.id)
    assert body["requests"][0]["can_schedule"] is True
    assert body["stocks"][0]["stock_percentage"] == "7.5"


async def test_feed_center_respects_tenant_scope(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    await create_feed_context(session, seeded)
    token = await login(client, "admin-b@example.com")

    response = await client.get("/api/v1/feed-center", headers=auth_headers(token))

    assert response.status_code == 200
    assert response.json()["requests"] == []
    assert response.json()["stocks"] == []


async def test_schedule_request_creates_delivery_and_traceable_histories(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    _feed_type, silo, request = await create_feed_context(session, seeded)
    token = await login(client, "technician-a@example.com")
    scheduled_for = datetime.now(UTC) + timedelta(days=1)

    response = await client.post(
        f"/api/v1/feed-center/requests/{request.id}/schedule",
        headers=auth_headers(token),
        json={
            "scheduled_for": scheduled_for.isoformat(),
            "quantity_kg": "5200",
            "silo_id": str(silo.id),
            "source_reference": "ROTA-14",
            "note": "Entrega incluída na rota de amanhã.",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["request_status"] == "SCHEDULED"
    delivery = await session.get(FeedDelivery, uuid.UUID(body["delivery_id"]))
    assert delivery is not None
    assert delivery.quantity_kg == Decimal("5200")
    assert delivery.status == "SCHEDULED"
    request_history = list(
        (
            await session.scalars(
                select(FeedRequestStatusHistory)
                .where(FeedRequestStatusHistory.feed_request_id == request.id)
                .order_by(FeedRequestStatusHistory.created_at)
            )
        ).all()
    )
    delivery_history = list(
        (
            await session.scalars(
                select(FeedDeliveryStatusHistory).where(
                    FeedDeliveryStatusHistory.delivery_id == delivery.id
                )
            )
        ).all()
    )
    assert [row.new_status for row in request_history] == ["SUBMITTED", "SCHEDULED"]
    assert [row.new_status for row in delivery_history] == ["SCHEDULED"]


async def test_request_transition_rejects_invalid_regression(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    _feed_type, _silo, request = await create_feed_context(
        session,
        seeded,
        status="UNDER_REVIEW",
    )
    token = await login(client, "technician-a@example.com")

    response = await client.patch(
        f"/api/v1/feed-center/requests/{request.id}",
        headers=auth_headers(token),
        json={"status": "RECEIVED", "note": "Tentativa de retorno de status."},
    )

    assert response.status_code == 409


async def test_farm_worker_can_cancel_only_own_submitted_request(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    _feed_type, _silo, request = await create_feed_context(session, seeded)
    worker_token = await login(client, "worker-a@example.com")

    response = await client.post(
        f"/api/v1/feed-center/requests/{request.id}/cancel",
        headers=auth_headers(worker_token),
        json={"note": "Pedido duplicado identificado antes da análise."},
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "CANCELLED"

    _feed_type_2, _silo_2, reviewed = await create_feed_context(
        session,
        seeded,
        status="UNDER_REVIEW",
    )
    forbidden = await client.post(
        f"/api/v1/feed-center/requests/{reviewed.id}/cancel",
        headers=auth_headers(worker_token),
        json={"note": "Tentativa após início da análise."},
    )
    assert forbidden.status_code == 403


async def test_confirm_delivery_updates_request_and_creates_stock_snapshot(
    client: AsyncClient,
    session: AsyncSession,
    seeded: dict[str, object],
) -> None:
    _feed_type, silo, request = await create_feed_context(session, seeded)
    technician_token = await login(client, "technician-a@example.com")
    worker_token = await login(client, "worker-a@example.com")
    schedule = await client.post(
        f"/api/v1/feed-center/requests/{request.id}/schedule",
        headers=auth_headers(technician_token),
        json={
            "scheduled_for": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
            "silo_id": str(silo.id),
            "note": "Entrega programada para o turno da tarde.",
        },
    )
    assert schedule.status_code == 201, schedule.text
    delivery_id = schedule.json()["delivery_id"]

    confirm = await client.post(
        f"/api/v1/feed-center/deliveries/{delivery_id}/confirm",
        headers=auth_headers(worker_token),
        json={
            "delivered_at": datetime.now(UTC).isoformat(),
            "received_quantity_kg": "4980",
            "stock_after_delivery_kg": "5720",
            "measurement_method": "MEASURED",
            "note": "Carga recebida e nível do silo conferido.",
        },
    )

    assert confirm.status_code == 200, confirm.text
    body = confirm.json()
    assert body["status"] == "DELIVERED"
    assert body["request_status"] == "DELIVERED"
    assert body["stock_snapshot_id"] is not None
    snapshot = await session.get(FeedStockSnapshot, uuid.UUID(body["stock_snapshot_id"]))
    assert snapshot is not None
    assert snapshot.quantity_kg == Decimal("5720")
    assert snapshot.data_quality == "CONFIRMED"

    duplicate = await client.post(
        f"/api/v1/feed-center/deliveries/{delivery_id}/confirm",
        headers=auth_headers(worker_token),
        json={
            "delivered_at": datetime.now(UTC).isoformat(),
            "received_quantity_kg": "4980",
            "stock_after_delivery_kg": "5720",
            "measurement_method": "MEASURED",
        },
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True
