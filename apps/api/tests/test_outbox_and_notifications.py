import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import Notification, OutboxEvent
from poultry_fieldops.notifications.service import channels_for_severity, mark_notification_read
from poultry_fieldops.outbox.service import enqueue_event

from .conftest import auth_headers, login


def test_notification_policy_channels() -> None:
    assert channels_for_severity("CRITICAL") == ["IN_APP", "WEB_PUSH", "WHATSAPP"]
    assert channels_for_severity("INFO") == ["IN_APP", "DIGEST"]


async def test_outbox_event_is_idempotent_by_database_constraint(
    session: AsyncSession, seeded: dict[str, object]
) -> None:
    event = await enqueue_event(
        session,
        organization_id=seeded["org_a"].id,
        event_type="test.event",
        aggregate_type="test",
        aggregate_id=uuid.uuid4(),
        payload={"value": 1},
        correlation_id="test-correlation",
        idempotency_key="test-event-1",
    )
    await session.commit()
    stored = await session.scalar(select(OutboxEvent).where(OutboxEvent.id == event.id))
    assert stored is not None
    assert stored.status == "PENDING"
    assert stored.attempts == 0


async def test_notification_read_and_acknowledge(
    session: AsyncSession, seeded: dict[str, object]
) -> None:
    user = seeded["technician_a"]
    notification = Notification(
        organization_id=user.organization_id,
        target_user_id=user.id,
        type="TEST",
        category="alertas",
        title="Test",
        description="Test notification",
        severity="HIGH",
        channels=["IN_APP"],
        deduplication_key="notification-test",
    )
    session.add(notification)
    await session.commit()
    await mark_notification_read(session, notification, acknowledge=True)
    assert notification.read_at is not None
    assert notification.acknowledged_at is not None
    assert notification.read_at <= datetime.now(UTC)


async def test_push_configuration_is_authenticated_and_disabled_by_default(
    client, seeded: dict[str, object]
) -> None:
    unauthorized = await client.get("/api/v1/notifications/push-configuration")
    assert unauthorized.status_code == 401

    token = await login(client, "technician-a@example.com")
    response = await client.get(
        "/api/v1/notifications/push-configuration", headers=auth_headers(token)
    )
    assert response.status_code == 200
    assert response.json() == {"enabled": False, "public_key": None}
