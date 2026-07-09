from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.feed_center.schemas import (
    FeedDeliveryConfirm,
    FeedRequestCancel,
    FeedRequestSchedule,
    FeedRequestTransition,
)
from poultry_fieldops.feed_center.service import (
    OPEN_REQUEST_STATUSES,
    record_delivery_status,
    record_request_status,
    request_is_overdue,
    resolve_delivery_scope,
    resolve_request_scope,
    scoped_farm_ids,
    stock_is_stale,
    stock_percentage,
)
from poultry_fieldops.models import (
    Farm,
    FeedDelivery,
    FeedDeliveryStatusHistory,
    FeedRequest,
    FeedRequestStatusHistory,
    FeedStockSnapshot,
    FeedType,
    Flock,
    Organization,
    PoultryHouse,
    Silo,
    User,
)

router = APIRouter(prefix="/feed-center", tags=["feed-center"])


def _serialize_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


@router.get("")
async def feed_center(
    status_filter: str | None = Query(default=None, alias="status"),
    urgency: str | None = None,
    farm_id: uuid.UUID | None = None,
    include_closed: bool = False,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    farm_ids = await scoped_farm_ids(session, context)
    if farm_id is not None:
        if farm_id not in farm_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Acesso à granja negado."
            )
        farm_ids = [farm_id]
    if not farm_ids:
        return {
            "role": next(iter(context.roles), "UNKNOWN"),
            "summary": {
                "open_requests": 0,
                "urgent_requests": 0,
                "overdue_requests": 0,
                "scheduled_deliveries": 0,
                "deliveries_due_today": 0,
                "low_stock": 0,
                "stale_stock": 0,
            },
            "farms": [],
            "requests": [],
            "deliveries": [],
            "stocks": [],
        }

    request_query = (
        select(FeedRequest, Farm, Flock, PoultryHouse, FeedType, Silo)
        .join(Farm, Farm.id == FeedRequest.farm_id)
        .join(Flock, Flock.id == FeedRequest.flock_id)
        .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
        .join(FeedType, FeedType.id == FeedRequest.feed_type_id)
        .outerjoin(Silo, Silo.id == FeedRequest.silo_id)
        .where(
            FeedRequest.organization_id == context.organization_id,
            FeedRequest.farm_id.in_(farm_ids),
        )
    )
    if not include_closed:
        request_query = request_query.where(FeedRequest.status.in_(sorted(OPEN_REQUEST_STATUSES)))
    if status_filter:
        request_query = request_query.where(FeedRequest.status == status_filter)
    if urgency:
        request_query = request_query.where(FeedRequest.urgency == urgency)
    request_query = request_query.order_by(
        case(
            (FeedRequest.urgency == "URGENT", 0),
            (FeedRequest.urgency == "ATTENTION", 1),
            else_=2,
        ),
        FeedRequest.desired_delivery_date,
        FeedRequest.created_at,
    )
    request_rows = list((await session.execute(request_query)).all())

    user_ids: set[uuid.UUID] = set()
    delivery_ids: set[uuid.UUID] = set()
    for feed_request, *_ in request_rows:
        user_ids.add(feed_request.requested_by)
        if feed_request.reviewed_by is not None:
            user_ids.add(feed_request.reviewed_by)
        if feed_request.linked_delivery_id is not None:
            delivery_ids.add(feed_request.linked_delivery_id)
    users = {
        row.id: row.full_name
        for row in (
            await session.scalars(select(User).where(User.id.in_(user_ids))) if user_ids else []
        )
    }
    linked_deliveries = {
        row.id: row
        for row in (
            await session.scalars(select(FeedDelivery).where(FeedDelivery.id.in_(delivery_ids)))
            if delivery_ids
            else []
        )
    }

    request_items: list[dict[str, object]] = []
    for feed_request, farm, flock, house, feed_type, silo in request_rows:
        linked_delivery = (
            linked_deliveries.get(feed_request.linked_delivery_id)
            if feed_request.linked_delivery_id is not None
            else None
        )
        request_items.append(
            {
                "id": feed_request.id,
                "farm_id": farm.id,
                "farm_name": farm.name,
                "poultry_house_name": house.name,
                "flock_id": flock.id,
                "flock_code": flock.code,
                "bird_age_days": max(0, (date.today() - flock.placed_at).days),
                "silo_id": silo.id if silo is not None else None,
                "silo_name": silo.name if silo is not None else None,
                "feed_type_id": feed_type.id,
                "feed_type": feed_type.name,
                "requested_quantity_kg": str(feed_request.requested_quantity_kg),
                "current_stock_kg": (
                    str(feed_request.current_stock_kg)
                    if feed_request.current_stock_kg is not None
                    else None
                ),
                "desired_delivery_date": feed_request.desired_delivery_date,
                "urgency": feed_request.urgency,
                "status": feed_request.status,
                "reason": feed_request.reason,
                "requested_by": feed_request.requested_by,
                "requested_by_name": users.get(feed_request.requested_by),
                "reviewed_by_name": users.get(feed_request.reviewed_by),
                "created_at": feed_request.created_at,
                "overdue": request_is_overdue(feed_request),
                "linked_delivery_id": feed_request.linked_delivery_id,
                "delivery_status": linked_delivery.status if linked_delivery is not None else None,
                "scheduled_for": (
                    _serialize_datetime(linked_delivery.scheduled_for)
                    if linked_delivery is not None
                    else None
                ),
                "can_schedule": context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN")
                and feed_request.status in {"SUBMITTED", "RECEIVED", "UNDER_REVIEW"},
                "can_review": context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN")
                and feed_request.status in {"SUBMITTED", "RECEIVED"},
                "can_cancel": (
                    context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN")
                    and feed_request.status not in {"DELIVERED", "CANCELLED"}
                )
                or (
                    context.has_any_role("FARM_WORKER")
                    and feed_request.requested_by == context.user_id
                    and feed_request.status == "SUBMITTED"
                ),
            }
        )

    delivery_query = (
        select(FeedDelivery, Farm, Flock, PoultryHouse, FeedType, Silo)
        .join(Farm, Farm.id == FeedDelivery.farm_id)
        .outerjoin(Flock, Flock.id == FeedDelivery.flock_id)
        .outerjoin(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
        .join(FeedType, FeedType.id == FeedDelivery.feed_type_id)
        .outerjoin(Silo, Silo.id == FeedDelivery.silo_id)
        .where(
            FeedDelivery.organization_id == context.organization_id,
            FeedDelivery.farm_id.in_(farm_ids),
        )
        .order_by(FeedDelivery.scheduled_for, FeedDelivery.created_at)
    )
    if not include_closed:
        delivery_query = delivery_query.where(FeedDelivery.status == "SCHEDULED")
    delivery_rows = list((await session.execute(delivery_query)).all())
    delivery_items = [
        {
            "id": delivery.id,
            "farm_id": farm.id,
            "farm_name": farm.name,
            "flock_id": flock.id if flock is not None else None,
            "flock_code": flock.code if flock is not None else None,
            "poultry_house_name": house.name if house is not None else None,
            "silo_id": silo.id if silo is not None else None,
            "silo_name": silo.name if silo is not None else None,
            "feed_type": feed_type.name,
            "quantity_kg": str(delivery.quantity_kg),
            "scheduled_for": _serialize_datetime(delivery.scheduled_for),
            "delivered_at": _serialize_datetime(delivery.delivered_at),
            "status": delivery.status,
            "source_reference": delivery.source_reference,
            "document_reference": delivery.document_reference,
            "notes": delivery.notes,
            "can_confirm": delivery.status == "SCHEDULED"
            and context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER"),
        }
        for delivery, farm, flock, house, feed_type, silo in delivery_rows
    ]

    stock_rows = list(
        (
            await session.execute(
                select(FeedStockSnapshot, Farm, Flock, PoultryHouse, FeedType, Silo)
                .join(Farm, Farm.id == FeedStockSnapshot.farm_id)
                .outerjoin(Flock, Flock.id == FeedStockSnapshot.flock_id)
                .outerjoin(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .join(FeedType, FeedType.id == FeedStockSnapshot.feed_type_id)
                .join(Silo, Silo.id == FeedStockSnapshot.silo_id)
                .where(
                    FeedStockSnapshot.organization_id == context.organization_id,
                    FeedStockSnapshot.farm_id.in_(farm_ids),
                )
                .order_by(FeedStockSnapshot.measured_at.desc())
            )
        ).all()
    )
    organization = await session.get(Organization, context.organization_id)
    configured_threshold = (organization.settings if organization is not None else {}).get(
        "feed_low_stock_threshold_kg", 1500
    )
    try:
        low_stock_threshold = Decimal(str(configured_threshold))
    except Exception:
        low_stock_threshold = Decimal("1500")

    latest_by_silo: dict[
        uuid.UUID,
        tuple[FeedStockSnapshot, Farm, Flock | None, PoultryHouse | None, FeedType, Silo],
    ] = {}
    for row in stock_rows:
        snapshot, farm, flock, house, feed_type, silo = row
        latest_by_silo.setdefault(
            snapshot.silo_id,
            (snapshot, farm, flock, house, feed_type, silo),
        )

    stock_items: list[dict[str, object]] = []
    for snapshot, farm, flock, house, feed_type, silo in latest_by_silo.values():
        stale = stock_is_stale(snapshot.measured_at)
        low = snapshot.quantity_kg <= low_stock_threshold
        stock_items.append(
            {
                "id": snapshot.id,
                "farm_id": farm.id,
                "farm_name": farm.name,
                "flock_id": flock.id if flock is not None else None,
                "flock_code": flock.code if flock is not None else None,
                "poultry_house_name": house.name if house is not None else None,
                "silo_id": silo.id,
                "silo_name": silo.name,
                "capacity_kg": str(silo.capacity_kg) if silo.capacity_kg is not None else None,
                "feed_type": feed_type.name,
                "quantity_kg": str(snapshot.quantity_kg),
                "stock_percentage": (
                    str(stock_percentage(snapshot.quantity_kg, silo.capacity_kg))
                    if stock_percentage(snapshot.quantity_kg, silo.capacity_kg) is not None
                    else None
                ),
                "measured_at": _serialize_datetime(snapshot.measured_at),
                "measurement_method": snapshot.measurement_method,
                "data_quality": snapshot.data_quality,
                "low_stock": low,
                "stale": stale,
                "notes": snapshot.notes,
            }
        )
    stock_items.sort(
        key=lambda item: (
            not bool(item["low_stock"]),
            not bool(item["stale"]),
            str(item["farm_name"]),
        )
    )

    today = datetime.now(UTC).date()
    scheduled_deliveries = [item for item in delivery_items if item["status"] == "SCHEDULED"]
    summary = {
        "open_requests": sum(
            1 for item in request_items if item["status"] in OPEN_REQUEST_STATUSES
        ),
        "urgent_requests": sum(
            1
            for item in request_items
            if item["status"] in OPEN_REQUEST_STATUSES and item["urgency"] == "URGENT"
        ),
        "overdue_requests": sum(1 for item in request_items if item["overdue"]),
        "scheduled_deliveries": len(scheduled_deliveries),
        "deliveries_due_today": sum(
            1
            for item in scheduled_deliveries
            if isinstance(item["scheduled_for"], datetime) and item["scheduled_for"].date() == today
        ),
        "low_stock": sum(1 for item in stock_items if item["low_stock"]),
        "stale_stock": sum(1 for item in stock_items if item["stale"]),
    }
    farm_rows = list(
        (
            await session.scalars(
                select(Farm)
                .where(Farm.organization_id == context.organization_id, Farm.id.in_(farm_ids))
                .order_by(Farm.name)
            )
        ).all()
    )
    return {
        "role": next(iter(context.roles), "UNKNOWN"),
        "summary": summary,
        "low_stock_threshold_kg": str(low_stock_threshold),
        "farms": [{"id": row.id, "name": row.name} for row in farm_rows],
        "requests": request_items,
        "deliveries": delivery_items,
        "stocks": stock_items,
    }


@router.get("/requests/{request_id}/history")
async def request_history(
    request_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_request_scope(session, context, request_id)
    rows = list(
        (
            await session.execute(
                select(FeedRequestStatusHistory, User)
                .join(User, User.id == FeedRequestStatusHistory.created_by)
                .where(FeedRequestStatusHistory.feed_request_id == request_id)
                .order_by(FeedRequestStatusHistory.created_at)
            )
        ).all()
    )
    return [
        {
            "id": history.id,
            "previous_status": history.previous_status,
            "new_status": history.new_status,
            "note": history.note,
            "changed_by": history.created_by,
            "changed_by_name": user.full_name,
            "created_at": history.created_at,
        }
        for history, user in rows
    ]


@router.patch("/requests/{request_id}")
async def transition_request(
    request_id: uuid.UUID,
    payload: FeedRequestTransition,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    row = await resolve_request_scope(session, context, request_id)
    previous = row.status
    record_request_status(
        session,
        request=row,
        new_status=payload.status,
        note=payload.note,
        actor_user_id=context.user_id,
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="feed_request.status_changed",
        entity_type="feed_request",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": previous},
        after={"status": row.status},
        reason=payload.note,
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.post("/requests/{request_id}/schedule", status_code=status.HTTP_201_CREATED)
async def schedule_request(
    request_id: uuid.UUID,
    payload: FeedRequestSchedule,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    feed_request = await resolve_request_scope(session, context, request_id)
    if feed_request.linked_delivery_id is not None:
        existing = await session.get(FeedDelivery, feed_request.linked_delivery_id)
        if existing is not None and existing.status in {"SCHEDULED", "DELIVERED"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A solicitação já possui uma entrega vinculada.",
            )
    if payload.scheduled_for < datetime.now(UTC) - timedelta(minutes=5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A entrega não pode ser programada no passado.",
        )
    silo_id = payload.silo_id or feed_request.silo_id
    if silo_id is not None:
        silo = await session.scalar(
            select(Silo).where(
                Silo.id == silo_id,
                Silo.organization_id == context.organization_id,
                Silo.farm_id == feed_request.farm_id,
            )
        )
        if silo is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Silo não encontrado."
            )
    quantity = payload.quantity_kg or feed_request.requested_quantity_kg
    delivery = FeedDelivery(
        organization_id=context.organization_id,
        farm_id=feed_request.farm_id,
        flock_id=feed_request.flock_id,
        silo_id=silo_id,
        feed_type_id=feed_request.feed_type_id,
        quantity_kg=quantity,
        scheduled_for=payload.scheduled_for,
        status="SCHEDULED",
        source_reference=payload.source_reference,
        notes=payload.note,
        created_by=context.user_id,
    )
    session.add(delivery)
    await session.flush()
    session.add(
        FeedDeliveryStatusHistory(
            organization_id=context.organization_id,
            delivery_id=delivery.id,
            previous_status=None,
            new_status="SCHEDULED",
            note=payload.note,
            created_by=context.user_id,
        )
    )
    previous_status = feed_request.status
    record_request_status(
        session,
        request=feed_request,
        new_status="SCHEDULED",
        note=payload.note,
        actor_user_id=context.user_id,
    )
    feed_request.linked_delivery_id = delivery.id
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="feed_delivery.scheduled",
        entity_type="feed_delivery",
        entity_id=delivery.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"request_status": previous_status},
        after={
            "request_status": feed_request.status,
            "scheduled_for": payload.scheduled_for.isoformat(),
            "quantity_kg": str(quantity),
        },
        reason=payload.note,
    )
    await session.commit()
    return {
        "request_id": feed_request.id,
        "request_status": feed_request.status,
        "delivery_id": delivery.id,
        "delivery_status": delivery.status,
        "scheduled_for": delivery.scheduled_for,
    }


@router.post("/requests/{request_id}/cancel")
async def cancel_request(
    request_id: uuid.UUID,
    payload: FeedRequestCancel,
    request: Request,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    feed_request = await resolve_request_scope(session, context, request_id)
    if context.has_any_role("FARM_WORKER") and not context.has_any_role(
        "ADMIN", "MANAGER", "TECHNICIAN"
    ):
        if feed_request.requested_by != context.user_id or feed_request.status != "SUBMITTED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="A solicitação não pode ser cancelada por este usuário.",
            )
    previous_status = feed_request.status
    record_request_status(
        session,
        request=feed_request,
        new_status="CANCELLED",
        note=payload.note,
        actor_user_id=context.user_id,
    )
    if feed_request.linked_delivery_id is not None:
        delivery = await session.get(FeedDelivery, feed_request.linked_delivery_id)
        if delivery is not None and delivery.status == "SCHEDULED":
            record_delivery_status(
                session,
                delivery=delivery,
                new_status="CANCELLED",
                note=payload.note,
                actor_user_id=context.user_id,
            )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="feed_request.cancelled",
        entity_type="feed_request",
        entity_id=feed_request.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": previous_status},
        after={"status": feed_request.status},
        reason=payload.note,
    )
    await session.commit()
    return {"id": feed_request.id, "status": feed_request.status}


@router.post("/deliveries/{delivery_id}/confirm")
async def confirm_delivery(
    delivery_id: uuid.UUID,
    payload: FeedDeliveryConfirm,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    delivery = await resolve_delivery_scope(session, context, delivery_id)
    if delivery.status == "DELIVERED":
        return {
            "id": delivery.id,
            "status": delivery.status,
            "delivered_at": delivery.delivered_at,
            "duplicate": True,
        }
    if delivery.status != "SCHEDULED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Somente entregas programadas podem ser confirmadas.",
        )
    if payload.delivered_at > datetime.now(UTC) + timedelta(hours=12):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O horário de recebimento não pode estar no futuro.",
        )
    previous_quantity = delivery.quantity_kg
    delivery.quantity_kg = payload.received_quantity_kg
    delivery.delivered_at = payload.delivered_at
    delivery.received_by = context.user_id
    record_delivery_status(
        session,
        delivery=delivery,
        new_status="DELIVERED",
        note=payload.note,
        actor_user_id=context.user_id,
    )

    linked_request = await session.scalar(
        select(FeedRequest).where(FeedRequest.linked_delivery_id == delivery.id)
    )
    if linked_request is not None and linked_request.status != "DELIVERED":
        record_request_status(
            session,
            request=linked_request,
            new_status="DELIVERED",
            note=payload.note or "Entrega confirmada.",
            actor_user_id=context.user_id,
        )

    stock_snapshot_id: uuid.UUID | None = None
    if payload.stock_after_delivery_kg is not None:
        if delivery.silo_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Informe um silo na entrega para registrar o estoque após o recebimento.",
            )
        snapshot = FeedStockSnapshot(
            organization_id=context.organization_id,
            farm_id=delivery.farm_id,
            flock_id=delivery.flock_id,
            silo_id=delivery.silo_id,
            feed_type_id=delivery.feed_type_id,
            quantity_kg=payload.stock_after_delivery_kg,
            measured_at=payload.delivered_at,
            measurement_method=payload.measurement_method,
            data_quality=(
                "CONFIRMED" if payload.measurement_method in {"MEASURED", "SENSOR"} else "ESTIMATED"
            ),
            notes=payload.note,
            source="APP",
            created_by=context.user_id,
        )
        session.add(snapshot)
        await session.flush()
        stock_snapshot_id = snapshot.id

    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="feed_delivery.confirmed",
        entity_type="feed_delivery",
        entity_id=delivery.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": "SCHEDULED", "quantity_kg": str(previous_quantity)},
        after={
            "status": delivery.status,
            "quantity_kg": str(delivery.quantity_kg),
            "delivered_at": payload.delivered_at.isoformat(),
            "stock_snapshot_id": str(stock_snapshot_id) if stock_snapshot_id else None,
        },
        reason=payload.note,
    )
    await session.commit()
    return {
        "id": delivery.id,
        "status": delivery.status,
        "delivered_at": delivery.delivered_at,
        "received_quantity_kg": str(delivery.quantity_kg),
        "stock_snapshot_id": stock_snapshot_id,
        "request_status": linked_request.status if linked_request is not None else None,
        "duplicate": False,
    }


@router.get("/deliveries/{delivery_id}/history")
async def delivery_history(
    delivery_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_delivery_scope(session, context, delivery_id)
    rows = list(
        (
            await session.execute(
                select(FeedDeliveryStatusHistory, User)
                .join(User, User.id == FeedDeliveryStatusHistory.created_by)
                .where(FeedDeliveryStatusHistory.delivery_id == delivery_id)
                .order_by(FeedDeliveryStatusHistory.created_at)
            )
        ).all()
    )
    return [
        {
            "id": history.id,
            "previous_status": history.previous_status,
            "new_status": history.new_status,
            "note": history.note,
            "changed_by": history.created_by,
            "changed_by_name": user.full_name,
            "created_at": history.created_at,
        }
        for history, user in rows
    ]
