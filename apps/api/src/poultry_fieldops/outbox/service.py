import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import OutboxEvent


async def enqueue_event(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    event_type: str,
    aggregate_type: str,
    aggregate_id: uuid.UUID,
    payload: dict[str, object],
    correlation_id: str,
    idempotency_key: str,
) -> OutboxEvent:
    event = OutboxEvent(
        organization_id=organization_id,
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=payload,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
    )
    session.add(event)
    return event
