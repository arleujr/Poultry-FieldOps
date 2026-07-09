from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import TypedDict

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_flock_scope
from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import (
    DailyRecord,
    Farm,
    FeedDelivery,
    FeedRequest,
    FeedStockSnapshot,
    FeedType,
    Flock,
    FlockCloseout,
    FlockWithdrawal,
    InterFlockPeriod,
    InterFlockTask,
    Necropsy,
    Organization,
    PoultryHouse,
    ScheduledActivity,
    SwabCollection,
    TechnicalDiaryEntry,
    TechnicalVisit,
    WeightMeasurement,
)

DEFAULT_SCHEDULE: list[dict[str, object]] = [
    {
        "activity_type": "WEIGHING",
        "title": "Pesagem de 7 dias",
        "age_days": 7,
        "owner": "FARM_WORKER",
    },
    {
        "activity_type": "NECROPSY",
        "title": "Avaliação técnica do lote",
        "age_days": 7,
        "owner": "TECHNICIAN",
    },
    {
        "activity_type": "WEIGHING",
        "title": "Pesagem de 14 dias",
        "age_days": 14,
        "owner": "FARM_WORKER",
    },
    {
        "activity_type": "WEIGHING",
        "title": "Pesagem de 21 dias",
        "age_days": 21,
        "owner": "FARM_WORKER",
    },
    {"activity_type": "SWAB", "title": "Coleta de swab", "age_days": 21, "owner": "TECHNICIAN"},
    {
        "activity_type": "WEIGHING",
        "title": "Pesagem de 28 dias",
        "age_days": 28,
        "owner": "FARM_WORKER",
    },
    {
        "activity_type": "WEIGHING",
        "title": "Pesagem de 35 dias",
        "age_days": 35,
        "owner": "FARM_WORKER",
    },
    {
        "activity_type": "WITHDRAWAL_PREPARATION",
        "title": "Preparar retirada do lote",
        "age_days": 40,
        "owner": "TECHNICIAN",
    },
]


class TimelineEvent(TypedDict):
    id: str
    type: str
    occurred_at: datetime
    title: str
    description: str
    metadata: dict[str, object]


DEFAULT_INTER_FLOCK_TASKS = [
    "Retirada concluída",
    "Manejo ou retirada da cama",
    "Limpeza dos comedouros",
    "Limpeza dos bebedouros",
    "Limpeza dos equipamentos",
    "Desinfecção",
    "Controle de pragas",
    "Manutenção do aviário",
    "Preparação da cama",
    "Montagem dos equipamentos",
    "Pré-aquecimento",
    "Inspeção final",
]


async def resolve_house_and_farm(
    session: AsyncSession,
    context: AuthContext,
    poultry_house_id: uuid.UUID,
) -> tuple[PoultryHouse, Farm]:
    row = (
        await session.execute(
            select(PoultryHouse, Farm)
            .join(Farm, Farm.id == PoultryHouse.farm_id)
            .where(
                PoultryHouse.id == poultry_house_id,
                PoultryHouse.organization_id == context.organization_id,
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aviário não encontrado.")
    house, farm = row
    if context.has_any_role("ADMIN"):
        return house, farm
    if context.has_any_role("MANAGER") and context.team_id == farm.team_id:
        return house, farm
    if farm.id in context.farm_ids:
        return house, farm
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso ao aviário negado.")


async def ensure_no_active_flock(
    session: AsyncSession,
    organization_id: uuid.UUID,
    poultry_house_id: uuid.UUID,
) -> None:
    active = await session.scalar(
        select(Flock.id).where(
            Flock.organization_id == organization_id,
            Flock.poultry_house_id == poultry_house_id,
            Flock.status.in_(
                ["PLANNED", "PLACEMENT_PENDING", "ACTIVE", "PARTIAL_WITHDRAWAL", "CLOSING"]
            ),
        )
    )
    if active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O aviário já possui um lote ativo ou em preparação.",
        )


async def create_flock_schedule(
    session: AsyncSession,
    *,
    flock: Flock,
    team_id: uuid.UUID,
    farm_id: uuid.UUID,
    assigned_technician_id: uuid.UUID | None,
    assigned_farm_worker_id: uuid.UUID | None,
    created_by: uuid.UUID,
) -> list[ScheduledActivity]:
    organization = await session.get(Organization, flock.organization_id)
    schedule_data: object = None
    if organization is not None:
        templates = organization.settings.get("broiler_schedule_templates", {})
        if isinstance(templates, dict):
            schedule_data = templates.get(flock.schedule_template_code or "BROILER_STANDARD_V1")
    entries = schedule_data if isinstance(schedule_data, list) else DEFAULT_SCHEDULE
    activities: list[ScheduledActivity] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        raw_age_days = entry.get("age_days", 0)
        age_days = raw_age_days if isinstance(raw_age_days, int) else 0
        owner = str(entry.get("owner", "TECHNICIAN"))
        assigned_to = assigned_farm_worker_id if owner == "FARM_WORKER" else assigned_technician_id
        due_date = flock.placed_at + timedelta(days=age_days)
        activity = ScheduledActivity(
            organization_id=flock.organization_id,
            team_id=team_id,
            farm_id=farm_id,
            flock_id=flock.id,
            activity_type=str(entry.get("activity_type", "FOLLOW_UP")),
            title=str(entry.get("title", "Atividade do lote")),
            description=str(entry.get("description")) if entry.get("description") else None,
            due_at=datetime.combine(due_date, time(hour=12), tzinfo=UTC),
            assigned_to=assigned_to,
            status="PENDING",
            priority=str(entry.get("priority", "NORMAL")),
            execution_role=owner,
            all_day=True,
            source_template=flock.schedule_template_code or "BROILER_STANDARD_V1",
            created_by=created_by,
        )
        session.add(activity)
        activities.append(activity)
    await session.flush()
    return activities


async def create_inter_flock_period(
    session: AsyncSession,
    *,
    flock: Flock,
    expected_next_placement: date | None,
    created_by: uuid.UUID,
) -> InterFlockPeriod:
    period = InterFlockPeriod(
        organization_id=flock.organization_id,
        poultry_house_id=flock.poultry_house_id,
        previous_flock_id=flock.id,
        started_on=flock.closed_at or date.today(),
        expected_next_placement=expected_next_placement,
        status="ACTIVE",
        created_by=created_by,
    )
    session.add(period)
    await session.flush()
    for index, title in enumerate(DEFAULT_INTER_FLOCK_TASKS):
        due_on = period.started_on + timedelta(days=min(index // 3, 4))
        session.add(
            InterFlockTask(
                organization_id=flock.organization_id,
                inter_flock_period_id=period.id,
                title=title,
                due_on=due_on,
                status="PENDING",
                created_by=created_by,
            )
        )
    return period


async def flock_timeline(
    session: AsyncSession,
    context: AuthContext,
    flock_id: uuid.UUID,
) -> list[TimelineEvent]:
    flock, _house, _farm = await resolve_flock_scope(session, context, flock_id)
    events: list[TimelineEvent] = [
        {
            "id": str(flock.id),
            "type": "FLOCK_PLACED",
            "occurred_at": datetime.combine(
                flock.placed_at, flock.placement_time or time.min, tzinfo=UTC
            ),
            "title": "Lote alojado",
            "description": f"{flock.initial_bird_count} aves alojadas no início do ciclo.",
            "metadata": {
                "status": flock.status,
                "sex": flock.sex,
                "genetic_line": flock.genetic_line,
            },
        }
    ]

    daily_rows = list(
        (
            await session.scalars(
                select(DailyRecord)
                .where(
                    DailyRecord.flock_id == flock_id, DailyRecord.confirmation_status == "CONFIRMED"
                )
                .order_by(DailyRecord.record_date)
            )
        ).all()
    )
    for daily_record in daily_rows:
        parts = []
        if daily_record.mortality_count is not None:
            parts.append(f"mortalidade: {daily_record.mortality_count}")
        if daily_record.cull_count is not None:
            parts.append(f"refugagem: {daily_record.cull_count}")
        events.append(
            {
                "id": str(daily_record.id),
                "type": "DAILY_RECORD",
                "occurred_at": datetime.combine(
                    daily_record.record_date, time(hour=12), tzinfo=UTC
                ),
                "title": "Registro diário confirmado",
                "description": ", ".join(parts) if parts else "Registro operacional confirmado.",
                "metadata": {
                    "source": daily_record.source,
                    "data_quality": daily_record.data_quality,
                },
            }
        )

    weights = list(
        (
            await session.scalars(
                select(WeightMeasurement)
                .where(WeightMeasurement.flock_id == flock_id)
                .order_by(WeightMeasurement.measured_at)
            )
        ).all()
    )
    for weight in weights:
        events.append(
            {
                "id": str(weight.id),
                "type": "WEIGHT_MEASUREMENT",
                "occurred_at": weight.measured_at,
                "title": "Pesagem registrada",
                "description": f"Peso médio de {weight.average_weight_g} g em amostra de {weight.sample_size or 'tamanho não informado'}.",
                "metadata": {"age_days": weight.bird_age_days, "source": weight.source},
            }
        )

    deliveries = list(
        (
            await session.execute(
                select(FeedDelivery, FeedType)
                .join(FeedType, FeedType.id == FeedDelivery.feed_type_id)
                .where(FeedDelivery.flock_id == flock_id)
            )
        ).all()
    )
    for delivery, feed_type in deliveries:
        events.append(
            {
                "id": str(delivery.id),
                "type": "FEED_DELIVERY",
                "occurred_at": delivery.delivered_at or delivery.scheduled_for,
                "title": "Entrega de ração",
                "description": f"{delivery.quantity_kg} kg de {feed_type.name}.",
                "metadata": {"status": delivery.status},
            }
        )

    stocks = list(
        (
            await session.execute(
                select(FeedStockSnapshot, FeedType)
                .join(FeedType, FeedType.id == FeedStockSnapshot.feed_type_id)
                .where(FeedStockSnapshot.flock_id == flock_id)
            )
        ).all()
    )
    for stock, feed_type in stocks:
        events.append(
            {
                "id": str(stock.id),
                "type": "FEED_STOCK",
                "occurred_at": stock.measured_at,
                "title": "Estoque de ração atualizado",
                "description": f"{stock.quantity_kg} kg de {feed_type.name}.",
                "metadata": {
                    "data_quality": stock.data_quality,
                    "method": stock.measurement_method,
                },
            }
        )

    requests = list(
        (await session.scalars(select(FeedRequest).where(FeedRequest.flock_id == flock_id))).all()
    )
    for feed_request in requests:
        events.append(
            {
                "id": str(feed_request.id),
                "type": "FEED_REQUEST",
                "occurred_at": feed_request.created_at,
                "title": "Solicitação de ração",
                "description": f"Solicitação de {feed_request.requested_quantity_kg} kg para {feed_request.desired_delivery_date.strftime('%d/%m/%Y')}.",
                "metadata": {"status": feed_request.status, "urgency": feed_request.urgency},
            }
        )

    visits = list(
        (
            await session.scalars(select(TechnicalVisit).where(TechnicalVisit.flock_id == flock_id))
        ).all()
    )
    for visit in visits:
        events.append(
            {
                "id": str(visit.id),
                "type": "TECHNICAL_VISIT",
                "occurred_at": visit.completed_at or visit.started_at or visit.scheduled_for,
                "title": "Visita técnica",
                "description": visit.findings or visit.reason or "Visita técnica registrada.",
                "metadata": {"status": visit.status},
            }
        )

    diary = list(
        (
            await session.scalars(
                select(TechnicalDiaryEntry).where(TechnicalDiaryEntry.flock_id == flock_id)
            )
        ).all()
    )
    for diary_entry in diary:
        events.append(
            {
                "id": str(diary_entry.id),
                "type": "TECHNICAL_DIARY",
                "occurred_at": diary_entry.created_at,
                "title": diary_entry.entry_type.replace("_", " ").title(),
                "description": diary_entry.description,
                "metadata": {"visibility": diary_entry.visibility},
            }
        )

    necropsies = list(
        (await session.scalars(select(Necropsy).where(Necropsy.flock_id == flock_id))).all()
    )
    for necropsy in necropsies:
        events.append(
            {
                "id": str(necropsy.id),
                "type": "NECROPSY",
                "occurred_at": necropsy.occurred_at,
                "title": "Necropsia registrada",
                "description": necropsy.technical_conclusion
                or f"{necropsy.birds_evaluated} aves avaliadas.",
                "metadata": {"reason": necropsy.reason, "age_days": necropsy.bird_age_days},
            }
        )

    swabs = list(
        (
            await session.scalars(select(SwabCollection).where(SwabCollection.flock_id == flock_id))
        ).all()
    )
    for swab in swabs:
        events.append(
            {
                "id": str(swab.id),
                "type": "SWAB_COLLECTION",
                "occurred_at": swab.collected_at or swab.scheduled_for,
                "title": "Coleta de swab",
                "description": swab.notes or swab.collection_type,
                "metadata": {"status": swab.status, "laboratory": swab.laboratory},
            }
        )

    withdrawals = list(
        (
            await session.scalars(
                select(FlockWithdrawal).where(FlockWithdrawal.flock_id == flock_id)
            )
        ).all()
    )
    for withdrawal in withdrawals:
        events.append(
            {
                "id": str(withdrawal.id),
                "type": "FLOCK_WITHDRAWAL",
                "occurred_at": withdrawal.occurred_at,
                "title": "Retirada de aves",
                "description": f"{withdrawal.bird_count} aves — {withdrawal.withdrawal_type.lower()}.",
                "metadata": {"destination": withdrawal.destination},
            }
        )

    closeout = await session.scalar(select(FlockCloseout).where(FlockCloseout.flock_id == flock_id))
    if closeout is not None:
        events.append(
            {
                "id": str(closeout.id),
                "type": "FLOCK_CLOSEOUT",
                "occurred_at": datetime.combine(closeout.closed_on, time(hour=18), tzinfo=UTC),
                "title": "Lote encerrado",
                "description": closeout.notes or "Fechamento consolidado.",
                "metadata": {
                    "mortality_percentage": str(closeout.mortality_percentage),
                    "viability_percentage": str(closeout.viability_percentage),
                },
            }
        )

    events.sort(key=lambda item: item["occurred_at"], reverse=True)
    return events
