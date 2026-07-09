from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_farm_scope
from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import (
    Farm,
    FeedDelivery,
    FeedDeliveryStatusHistory,
    FeedRequest,
    FeedRequestStatusHistory,
)

OPEN_REQUEST_STATUSES = {"SUBMITTED", "RECEIVED", "UNDER_REVIEW", "SCHEDULED"}
TERMINAL_REQUEST_STATUSES = {"DELIVERED", "CANCELLED"}
REQUEST_TRANSITIONS: dict[str, set[str]] = {
    "SUBMITTED": {"RECEIVED", "UNDER_REVIEW", "SCHEDULED", "CANCELLED"},
    "RECEIVED": {"UNDER_REVIEW", "SCHEDULED", "CANCELLED"},
    "UNDER_REVIEW": {"SCHEDULED", "CANCELLED"},
    "SCHEDULED": {"DELIVERED", "CANCELLED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}


async def scoped_farm_ids(session: AsyncSession, context: AuthContext) -> list[uuid.UUID]:
    query = select(Farm.id).where(
        Farm.organization_id == context.organization_id,
        Farm.active.is_(True),
    )
    if context.has_any_role("ADMIN"):
        return list((await session.scalars(query)).all())
    if context.has_any_role("MANAGER"):
        if context.team_id is None:
            return []
        return list((await session.scalars(query.where(Farm.team_id == context.team_id))).all())
    return list(context.farm_ids)


async def resolve_request_scope(
    session: AsyncSession,
    context: AuthContext,
    request_id: uuid.UUID,
) -> FeedRequest:
    row = await session.scalar(
        select(FeedRequest).where(
            FeedRequest.id == request_id,
            FeedRequest.organization_id == context.organization_id,
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Solicitação de ração não encontrada.",
        )
    await resolve_farm_scope(session, context, row.farm_id)
    return row


async def resolve_delivery_scope(
    session: AsyncSession,
    context: AuthContext,
    delivery_id: uuid.UUID,
) -> FeedDelivery:
    row = await session.scalar(
        select(FeedDelivery).where(
            FeedDelivery.id == delivery_id,
            FeedDelivery.organization_id == context.organization_id,
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Entrega de ração não encontrada.",
        )
    await resolve_farm_scope(session, context, row.farm_id)
    return row


def ensure_request_transition(current: str, target: str) -> None:
    if current == target:
        return
    if target not in REQUEST_TRANSITIONS.get(current, set()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transição de {current} para {target} não é permitida.",
        )


def record_request_status(
    session: AsyncSession,
    *,
    request: FeedRequest,
    new_status: str,
    note: str | None,
    actor_user_id: uuid.UUID,
) -> None:
    previous = request.status
    ensure_request_transition(previous, new_status)
    request.status = new_status
    request.reviewed_by = actor_user_id
    session.add(
        FeedRequestStatusHistory(
            organization_id=request.organization_id,
            feed_request_id=request.id,
            previous_status=previous,
            new_status=new_status,
            note=note,
            created_by=actor_user_id,
        )
    )


def record_delivery_status(
    session: AsyncSession,
    *,
    delivery: FeedDelivery,
    new_status: str,
    note: str | None,
    actor_user_id: uuid.UUID,
) -> None:
    previous = delivery.status
    delivery.status = new_status
    session.add(
        FeedDeliveryStatusHistory(
            organization_id=delivery.organization_id,
            delivery_id=delivery.id,
            previous_status=previous,
            new_status=new_status,
            note=note,
            created_by=actor_user_id,
        )
    )


def request_is_overdue(request: FeedRequest, today: date | None = None) -> bool:
    reference = today or datetime.now(UTC).date()
    return request.status in OPEN_REQUEST_STATUSES and request.desired_delivery_date < reference


def stock_is_stale(measured_at: datetime, now: datetime | None = None) -> bool:
    reference = now or datetime.now(UTC)
    value = measured_at if measured_at.tzinfo is not None else measured_at.replace(tzinfo=UTC)
    return reference - value > timedelta(hours=48)


def stock_percentage(quantity_kg: Decimal, capacity_kg: Decimal | None) -> Decimal | None:
    if capacity_kg is None or capacity_kg <= 0:
        return None
    return (quantity_kg / capacity_kg * Decimal("100")).quantize(Decimal("0.1"))
