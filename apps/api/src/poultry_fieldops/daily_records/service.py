import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_flock_scope
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.context import AuthContext
from poultry_fieldops.daily_records.schemas import DailyRecordCorrection, DailyRecordCreate
from poultry_fieldops.models import CullRecord, DailyRecord, DailyRecordRevision, MortalityRecord
from poultry_fieldops.outbox.service import enqueue_event

CORRECTABLE_FIELDS = {"mortality_count", "cull_count"}


async def calculate_live_birds(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    flock_id: uuid.UUID,
    initial_bird_count: int,
    through_date: object,
    current_mortality: int,
    current_culls: int,
) -> int:
    mortality, culls = (
        await session.execute(
            select(
                func.coalesce(func.sum(DailyRecord.mortality_count), 0),
                func.coalesce(func.sum(DailyRecord.cull_count), 0),
            ).where(
                DailyRecord.organization_id == organization_id,
                DailyRecord.flock_id == flock_id,
                DailyRecord.confirmation_status == "CONFIRMED",
                DailyRecord.record_date < through_date,
            )
        )
    ).one()
    return max(
        0, initial_bird_count - int(mortality) - int(culls) - current_mortality - current_culls
    )


async def create_daily_record(
    session: AsyncSession,
    *,
    payload: DailyRecordCreate,
    context: AuthContext,
    correlation_id: str,
) -> DailyRecord:
    existing = await session.scalar(
        select(DailyRecord).where(
            DailyRecord.organization_id == context.organization_id,
            (DailyRecord.idempotency_key == payload.idempotency_key)
            | (DailyRecord.client_generated_id == payload.client_generated_id),
        )
    )
    if existing is not None:
        return existing

    flock, house, _farm = await resolve_flock_scope(session, context, payload.flock_id)
    if house.id != payload.poultry_house_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Aviário incompatível com o lote.",
        )

    if payload.record_date < flock.placed_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O registro não pode ser anterior ao alojamento.",
        )

    if payload.confirmation_status == "CONFIRMED":
        duplicate = await session.scalar(
            select(DailyRecord.id).where(
                DailyRecord.organization_id == context.organization_id,
                DailyRecord.flock_id == payload.flock_id,
                DailyRecord.poultry_house_id == payload.poultry_house_id,
                DailyRecord.record_date == payload.record_date,
                DailyRecord.confirmation_status == "CONFIRMED",
            )
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Já existe registro confirmado para esta data.",
            )

    estimated_live_birds = await calculate_live_birds(
        session,
        organization_id=context.organization_id,
        flock_id=flock.id,
        initial_bird_count=flock.initial_bird_count,
        through_date=payload.record_date,
        current_mortality=payload.mortality_count,
        current_culls=payload.cull_count,
    )
    record = DailyRecord(
        organization_id=context.organization_id,
        flock_id=flock.id,
        poultry_house_id=house.id,
        record_date=payload.record_date,
        bird_age_days=max(0, (payload.record_date - flock.placed_at).days),
        mortality_count=payload.mortality_count,
        cull_count=payload.cull_count,
        estimated_live_birds=estimated_live_birds,
        source=payload.source,
        confirmation_status=payload.confirmation_status,
        client_generated_id=payload.client_generated_id,
        idempotency_key=payload.idempotency_key,
        created_by=context.user_id,
        confirmed_by=context.user_id if payload.confirmation_status == "CONFIRMED" else None,
        confirmed_at=datetime.now(UTC) if payload.confirmation_status == "CONFIRMED" else None,
        data_quality={"estimated_live_birds": "calculated"},
    )
    session.add(record)
    await session.flush()

    if payload.confirmation_status == "CONFIRMED":
        session.add_all(
            [
                MortalityRecord(
                    organization_id=record.organization_id,
                    daily_record_id=record.id,
                    flock_id=record.flock_id,
                    count=record.mortality_count or 0,
                    created_by=context.user_id,
                ),
                CullRecord(
                    organization_id=record.organization_id,
                    daily_record_id=record.id,
                    flock_id=record.flock_id,
                    count=record.cull_count or 0,
                    created_by=context.user_id,
                ),
            ]
        )
        await enqueue_event(
            session,
            organization_id=context.organization_id,
            event_type="daily_record.confirmed",
            aggregate_type="daily_record",
            aggregate_id=record.id,
            payload={"daily_record_id": str(record.id), "flock_id": str(record.flock_id)},
            correlation_id=correlation_id,
            idempotency_key=f"daily-record-confirmed:{record.id}",
        )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="daily_record.created",
        entity_type="daily_record",
        entity_id=record.id,
        source=payload.source,
        correlation_id=correlation_id,
        after={
            "status": record.confirmation_status,
            "record_date": record.record_date.isoformat(),
            "mortality_count": record.mortality_count,
            "cull_count": record.cull_count,
        },
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Registro duplicado."
        ) from exc
    await session.refresh(record)
    return record


async def correct_daily_record(
    session: AsyncSession,
    *,
    record: DailyRecord,
    payload: DailyRecordCorrection,
    context: AuthContext,
    correlation_id: str,
) -> DailyRecord:
    invalid_fields = set(payload.changes) - CORRECTABLE_FIELDS
    if invalid_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Campos não corrigíveis: {', '.join(sorted(invalid_fields))}",
        )
    before: dict[str, object] = {}
    after: dict[str, object] = {}
    for field_name, raw_value in payload.changes.items():
        if raw_value < 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Mortalidade e refugagem não podem ser negativas.",
            )
        previous = getattr(record, field_name)
        before[field_name] = previous
        after[field_name] = raw_value
        setattr(record, field_name, raw_value)
        session.add(
            DailyRecordRevision(
                organization_id=context.organization_id,
                daily_record_id=record.id,
                field_name=field_name,
                previous_value=previous,
                new_value=raw_value,
                reason=payload.reason,
                source=payload.source,
                created_by=context.user_id,
            )
        )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="daily_record.corrected",
        entity_type="daily_record",
        entity_id=record.id,
        source=payload.source,
        correlation_id=correlation_id,
        before=before,
        after=after,
        reason=payload.reason,
    )
    await enqueue_event(
        session,
        organization_id=context.organization_id,
        event_type="daily_record.corrected",
        aggregate_type="daily_record",
        aggregate_id=record.id,
        payload={"daily_record_id": str(record.id), "changes": after},
        correlation_id=correlation_id,
        idempotency_key=f"daily-record-corrected:{record.id}:{datetime.now(UTC).isoformat()}",
    )
    await session.commit()
    await session.refresh(record)
    return record
