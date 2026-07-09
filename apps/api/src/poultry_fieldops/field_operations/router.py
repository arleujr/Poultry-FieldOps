from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_farm_scope, resolve_flock_scope
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.feed_center.service import record_request_status
from poultry_fieldops.field_operations.metrics import (
    calculate_flock_metrics,
    latest_daily_mortality,
)
from poultry_fieldops.field_operations.schemas import (
    ActivityComplete,
    ActivityCreate,
    CloseoutCreate,
    DiaryEntryCreate,
    FeedDeliveryCreate,
    FeedRequestCreate,
    FeedRequestStatusUpdate,
    FeedStockCreate,
    FlockCreate,
    InterFlockTaskComplete,
    MedicationCreate,
    NecropsyCreate,
    SiloCreate,
    SwabComplete,
    SwabCreate,
    WeightCreate,
    WithdrawalCreate,
)
from poultry_fieldops.field_operations.service import (
    TimelineEvent,
    create_flock_schedule,
    create_inter_flock_period,
    ensure_no_active_flock,
    flock_timeline,
    resolve_house_and_farm,
)
from poultry_fieldops.models import (
    Farm,
    FeedDelivery,
    FeedRequest,
    FeedRequestStatusHistory,
    FeedStockSnapshot,
    FeedType,
    Flock,
    FlockCloseout,
    FlockWithdrawal,
    InterFlockPeriod,
    InterFlockTask,
    MedicationRecord,
    Necropsy,
    NecropsyFinding,
    Occurrence,
    Organization,
    PoultryHouse,
    Role,
    ScheduledActivity,
    ScheduledActivityHistory,
    Silo,
    SwabCollection,
    Team,
    TechnicalDiaryEntry,
    TechnicianFarmAssignment,
    User,
    UserFarmAssignment,
    UserRole,
    WeightMeasurement,
)

router = APIRouter(prefix="/field", tags=["field-operations"])


def _serialize_flock(flock: Flock, house: PoultryHouse, farm: Farm) -> dict[str, object]:
    return {
        "id": flock.id,
        "organization_id": flock.organization_id,
        "farm_id": farm.id,
        "farm_name": farm.name,
        "poultry_house_id": house.id,
        "poultry_house_name": house.name,
        "code": flock.code,
        "production_type": flock.production_type,
        "sex": flock.sex,
        "genetic_line": flock.genetic_line,
        "placed_at": flock.placed_at,
        "placement_time": flock.placement_time,
        "hatch_date": flock.hatch_date,
        "expected_withdrawal_date": flock.expected_withdrawal_date,
        "initial_bird_count": flock.initial_bird_count,
        "received_bird_count": flock.received_bird_count,
        "initial_average_weight_g": str(flock.initial_average_weight_g)
        if flock.initial_average_weight_g is not None
        else None,
        "initial_feed_stock_kg": str(flock.initial_feed_stock_kg)
        if flock.initial_feed_stock_kg is not None
        else None,
        "breeder_farm": flock.breeder_farm,
        "breeder_flock": flock.breeder_flock,
        "hatchery": flock.hatchery,
        "source_location": flock.source_location,
        "transport_reference": flock.transport_reference,
        "driver_name": flock.driver_name,
        "vehicle_description": flock.vehicle_description,
        "vehicle_plate": flock.vehicle_plate,
        "transport_mortality": flock.transport_mortality,
        "litter_type": flock.litter_type,
        "litter_condition": flock.litter_condition,
        "notes": flock.notes,
        "status": flock.status,
        "closed_at": flock.closed_at,
    }


async def _scoped_farm_ids(session: AsyncSession, context: AuthContext) -> list[uuid.UUID]:
    query = select(Farm.id).where(
        Farm.organization_id == context.organization_id,
        Farm.active.is_(True),
    )
    if context.has_any_role("ADMIN"):
        return list((await session.scalars(query)).all())
    if context.has_any_role("MANAGER"):
        if context.team_id is None:
            return []
        query = query.where(Farm.team_id == context.team_id)
        return list((await session.scalars(query)).all())
    return list(context.farm_ids)


async def _assigned_user_for_farm(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    farm_id: uuid.UUID,
    role_code: str,
) -> uuid.UUID | None:
    if role_code == "TECHNICIAN":
        direct = await session.scalar(
            select(TechnicianFarmAssignment.technician_id).where(
                TechnicianFarmAssignment.organization_id == organization_id,
                TechnicianFarmAssignment.farm_id == farm_id,
                TechnicianFarmAssignment.active.is_(True),
            )
        )
        if direct is not None:
            return direct
    assigned_user_id = await session.scalar(
        select(User.id)
        .join(UserFarmAssignment, UserFarmAssignment.user_id == User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            User.organization_id == organization_id,
            UserFarmAssignment.farm_id == farm_id,
            Role.code == role_code,
            User.active.is_(True),
        )
        .limit(1)
    )
    return assigned_user_id if isinstance(assigned_user_id, uuid.UUID) else None


def _portfolio_priority(item: dict[str, object]) -> int:
    value = item.get("priority_score")
    return value if isinstance(value, int) else 0


def _portfolio_age(item: dict[str, object]) -> int:
    metrics = item.get("metrics")
    if not isinstance(metrics, dict):
        return 0
    value = metrics.get("bird_age_days")
    return value if isinstance(value, int) else 0


def _portfolio_latest_weight(item: dict[str, object]) -> Decimal | None:
    metrics = item.get("metrics")
    if not isinstance(metrics, dict):
        return None
    value = metrics.get("latest_weight_g")
    if value is None:
        return None
    return Decimal(str(value))


def _manager_urgent(item: dict[str, object]) -> int:
    value = item.get("urgent_items")
    return value if isinstance(value, int) else 0


def _manager_pending(item: dict[str, object]) -> int:
    value = item.get("pending_records")
    return value if isinstance(value, int) else 0


@router.get("/dashboard")
async def field_dashboard(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    if context.has_any_role("MANAGER"):
        return await _manager_dashboard(session, context)
    if context.has_any_role("TECHNICIAN"):
        return await _technician_dashboard(session, context)
    return await _farm_worker_dashboard(session, context)


async def _farm_worker_dashboard(session: AsyncSession, context: AuthContext) -> dict[str, object]:
    farm_ids = await _scoped_farm_ids(session, context)
    rows = list(
        (
            await session.execute(
                select(Flock, PoultryHouse, Farm)
                .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .join(Farm, Farm.id == PoultryHouse.farm_id)
                .where(
                    Flock.organization_id == context.organization_id,
                    Farm.id.in_(farm_ids),
                    Flock.status.in_(["ACTIVE", "PARTIAL_WITHDRAWAL", "CLOSING"]),
                )
                .order_by(Flock.placed_at.desc())
            )
        ).all()
    )
    flocks = []
    for flock, house, farm in rows:
        flocks.append(
            {
                **_serialize_flock(flock, house, farm),
                "metrics": await calculate_flock_metrics(session, flock),
            }
        )
    pending_tasks = list(
        (
            await session.execute(
                select(ScheduledActivity, Farm, Flock)
                .join(Farm, Farm.id == ScheduledActivity.farm_id)
                .outerjoin(Flock, Flock.id == ScheduledActivity.flock_id)
                .where(
                    ScheduledActivity.organization_id == context.organization_id,
                    ScheduledActivity.farm_id.in_(farm_ids),
                    ScheduledActivity.status.in_(["PENDING", "IN_PROGRESS"]),
                    or_(
                        ScheduledActivity.assigned_to == context.user_id,
                        ScheduledActivity.assigned_to.is_(None),
                    ),
                )
                .order_by(ScheduledActivity.due_at)
                .limit(10)
            )
        ).all()
    )
    return {
        "role": "FARM_WORKER",
        "flocks": flocks,
        "pending_activities": [
            {
                "id": activity.id,
                "title": activity.title,
                "activity_type": activity.activity_type,
                "due_at": activity.due_at,
                "priority": activity.priority,
                "farm_name": farm.name,
                "flock_code": flock.code if flock else None,
            }
            for activity, farm, flock in pending_tasks
        ],
    }


async def _technician_dashboard(session: AsyncSession, context: AuthContext) -> dict[str, object]:
    farm_ids = await _scoped_farm_ids(session, context)
    rows = list(
        (
            await session.execute(
                select(Flock, PoultryHouse, Farm)
                .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .join(Farm, Farm.id == PoultryHouse.farm_id)
                .where(
                    Flock.organization_id == context.organization_id,
                    Farm.id.in_(farm_ids),
                    Flock.status.in_(["ACTIVE", "PARTIAL_WITHDRAWAL", "CLOSING"]),
                )
                .order_by(Flock.placed_at)
            )
        ).all()
    )
    organization = await session.get(Organization, context.organization_id)
    low_stock_threshold = Decimal(
        str(
            (organization.settings if organization else {}).get("feed_low_stock_threshold_kg", 1500)
        )
    )
    portfolio: list[dict[str, object]] = []
    total_live_birds = 0
    total_mortality = 0
    total_culls = 0
    missing_records = 0
    overdue_activities_total = 0
    open_occurrences_total = 0
    low_stock_total = 0
    today = date.today()
    for flock, house, farm in rows:
        metrics = await calculate_flock_metrics(session, flock)
        total_live_birds += int(metrics["estimated_live_birds"])
        total_mortality += int(metrics["cumulative_mortality"])
        total_culls += int(metrics["cumulative_culls"])
        reasons: list[str] = []
        priority_score = 0
        if metrics["last_record_date"] != today:
            missing_records += 1
            priority_score += 30
            reasons.append("Registro diário ainda não enviado")
        overdue = int(metrics["overdue_activities"])
        if overdue:
            overdue_activities_total += overdue
            priority_score += 40 + min(overdue * 5, 20)
            reasons.append(f"{overdue} atividade(s) vencida(s)")
        latest_mortality, recent_average = await latest_daily_mortality(session, flock.id)
        if (
            latest_mortality is not None
            and recent_average is not None
            and recent_average > 0
            and Decimal(latest_mortality) >= recent_average * Decimal(2)
        ):
            priority_score += 80
            reasons.append("Mortalidade acima da média recente")
        open_occurrences = int(
            await session.scalar(
                select(func.count(Occurrence.id)).where(
                    Occurrence.flock_id == flock.id,
                    Occurrence.status.in_(["OPEN", "AWAITING_TECHNICIAN", "REOPENED"]),
                )
            )
            or 0
        )
        if open_occurrences:
            open_occurrences_total += open_occurrences
            priority_score += 100
            reasons.append(f"{open_occurrences} ocorrência(s) aguardando resposta")
        stock = (
            Decimal(str(metrics["feed_stock_kg"])) if metrics["feed_stock_kg"] is not None else None
        )
        if stock is not None and stock < low_stock_threshold:
            low_stock_total += 1
            priority_score += 35
            reasons.append("Estoque de ração abaixo do limite")
        pending_feed_requests = int(
            await session.scalar(
                select(func.count(FeedRequest.id)).where(
                    FeedRequest.flock_id == flock.id,
                    FeedRequest.status.in_(["SUBMITTED", "RECEIVED", "UNDER_REVIEW"]),
                )
            )
            or 0
        )
        if pending_feed_requests:
            priority_score += 25
            reasons.append("Pedido de ração pendente")
        portfolio.append(
            {
                **_serialize_flock(flock, house, farm),
                "metrics": metrics,
                "priority_score": priority_score,
                "priority_reasons": reasons,
                "latest_mortality": latest_mortality,
                "recent_mortality_average": str(recent_average.quantize(Decimal("0.01")))
                if recent_average is not None
                else None,
            }
        )
    priority_portfolio = sorted(
        portfolio,
        key=lambda item: (-_portfolio_priority(item), str(item.get("farm_name", ""))),
    )
    pending_feed_requests_total = int(
        await session.scalar(
            select(func.count(FeedRequest.id)).where(
                FeedRequest.organization_id == context.organization_id,
                FeedRequest.farm_id.in_(farm_ids),
                FeedRequest.status.in_(["SUBMITTED", "RECEIVED", "UNDER_REVIEW"]),
            )
        )
        or 0
    )
    due_today = int(
        await session.scalar(
            select(func.count(ScheduledActivity.id)).where(
                ScheduledActivity.organization_id == context.organization_id,
                ScheduledActivity.farm_id.in_(farm_ids),
                ScheduledActivity.status.in_(["PENDING", "IN_PROGRESS"]),
                func.date(ScheduledActivity.due_at) == today,
            )
        )
        or 0
    )
    weighted = [item for item in portfolio if _portfolio_latest_weight(item) is not None]
    heaviest_flock = max(
        weighted,
        key=lambda item: _portfolio_latest_weight(item) or Decimal("0"),
        default=None,
    )
    oldest_flock: dict[str, object] | None = (
        max(portfolio, key=_portfolio_age) if portfolio else None
    )
    youngest_flock: dict[str, object] | None = (
        min(portfolio, key=_portfolio_age) if portfolio else None
    )
    return {
        "role": "TECHNICIAN",
        "summary": {
            "assigned_farms": len(farm_ids),
            "active_flocks": len(rows),
            "estimated_live_birds": total_live_birds,
            "cumulative_mortality": total_mortality,
            "cumulative_culls": total_culls,
            "missing_records": missing_records,
            "overdue_activities": overdue_activities_total,
            "open_occurrences": open_occurrences_total,
            "low_feed_stock": low_stock_total,
            "pending_feed_requests": pending_feed_requests_total,
            "activities_due_today": due_today,
        },
        "oldest_flock": oldest_flock,
        "youngest_flock": youngest_flock,
        "heaviest_flock": heaviest_flock,
        "priority_flocks": priority_portfolio,
    }


async def _manager_dashboard(session: AsyncSession, context: AuthContext) -> dict[str, object]:
    if context.team_id is None:
        return {"role": "MANAGER", "summary": {}, "technicians": []}
    technicians = list(
        (
            await session.execute(
                select(User)
                .join(UserRole, UserRole.user_id == User.id)
                .join(Role, Role.id == UserRole.role_id)
                .where(
                    User.organization_id == context.organization_id,
                    User.team_id == context.team_id,
                    Role.code == "TECHNICIAN",
                    User.active.is_(True),
                )
                .order_by(User.full_name)
            )
        )
        .scalars()
        .all()
    )
    items: list[dict[str, object]] = []
    total_farms: set[uuid.UUID] = set()
    total_live_birds = 0
    total_alerts = 0
    total_pending = 0
    for technician in technicians:
        farm_ids = set(
            (
                await session.scalars(
                    select(UserFarmAssignment.farm_id).where(
                        UserFarmAssignment.organization_id == context.organization_id,
                        UserFarmAssignment.user_id == technician.id,
                    )
                )
            ).all()
        )
        farm_ids.update(
            (
                await session.scalars(
                    select(TechnicianFarmAssignment.farm_id).where(
                        TechnicianFarmAssignment.organization_id == context.organization_id,
                        TechnicianFarmAssignment.technician_id == technician.id,
                        TechnicianFarmAssignment.active.is_(True),
                    )
                )
            ).all()
        )
        total_farms.update(farm_ids)
        flock_rows = list(
            (
                await session.execute(
                    select(Flock, PoultryHouse, Farm)
                    .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                    .join(Farm, Farm.id == PoultryHouse.farm_id)
                    .where(
                        Flock.organization_id == context.organization_id,
                        Farm.id.in_(farm_ids),
                        Flock.status.in_(["ACTIVE", "PARTIAL_WITHDRAWAL", "CLOSING"]),
                    )
                )
            ).all()
        )
        live_birds = 0
        pending_records = 0
        urgent_items = 0
        for flock, _house, _farm in flock_rows:
            metrics = await calculate_flock_metrics(session, flock)
            live_birds += int(metrics["estimated_live_birds"])
            if metrics["last_record_date"] != date.today():
                pending_records += 1
            urgent_items += int(
                await session.scalar(
                    select(func.count(Occurrence.id)).where(
                        Occurrence.flock_id == flock.id,
                        Occurrence.status.in_(["OPEN", "AWAITING_TECHNICIAN", "REOPENED"]),
                    )
                )
                or 0
            )
        total_live_birds += live_birds
        total_pending += pending_records
        total_alerts += urgent_items
        items.append(
            {
                "technician_id": technician.id,
                "technician_name": technician.full_name,
                "farm_count": len(farm_ids),
                "active_flocks": len(flock_rows),
                "estimated_live_birds": live_birds,
                "pending_records": pending_records,
                "urgent_items": urgent_items,
            }
        )
    items.sort(
        key=lambda item: (
            -_manager_urgent(item),
            -_manager_pending(item),
            str(item.get("technician_name", "")),
        )
    )
    return {
        "role": "MANAGER",
        "summary": {
            "technicians": len(technicians),
            "farms": len(total_farms),
            "estimated_live_birds": total_live_birds,
            "pending_records": total_pending,
            "urgent_items": total_alerts,
        },
        "technicians": items,
    }


@router.get("/farms")
async def list_field_farms(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    farm_ids = await _scoped_farm_ids(session, context)
    rows = list(
        (
            await session.execute(
                select(Farm, Team)
                .join(Team, Team.id == Farm.team_id)
                .where(Farm.id.in_(farm_ids))
                .order_by(Farm.name)
            )
        ).all()
    )
    result = []
    for farm, team in rows:
        active_flocks = int(
            await session.scalar(
                select(func.count(Flock.id))
                .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .where(
                    PoultryHouse.farm_id == farm.id,
                    Flock.status.in_(["ACTIVE", "PARTIAL_WITHDRAWAL", "CLOSING"]),
                )
            )
            or 0
        )
        result.append(
            {
                "id": farm.id,
                "name": farm.name,
                "city": farm.city,
                "state": farm.state,
                "team_id": team.id,
                "team_name": team.name,
                "active_flocks": active_flocks,
            }
        )
    return result


@router.get("/farms/{farm_id}")
async def farm_detail(
    farm_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    farm = await resolve_farm_scope(session, context, farm_id)
    houses = list(
        (
            await session.scalars(
                select(PoultryHouse)
                .where(PoultryHouse.farm_id == farm.id, PoultryHouse.active.is_(True))
                .order_by(PoultryHouse.name)
            )
        ).all()
    )
    flocks = list(
        (
            await session.execute(
                select(Flock, PoultryHouse)
                .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .where(PoultryHouse.farm_id == farm.id)
                .order_by(Flock.placed_at.desc())
            )
        ).all()
    )
    flock_items = []
    for flock, house in flocks:
        flock_items.append(
            {
                **_serialize_flock(flock, house, farm),
                "metrics": await calculate_flock_metrics(session, flock),
            }
        )
    return {
        "id": farm.id,
        "name": farm.name,
        "city": farm.city,
        "state": farm.state,
        "team_id": farm.team_id,
        "houses": [{"id": row.id, "name": row.name, "capacity": row.capacity} for row in houses],
        "flocks": flock_items,
    }


@router.get("/flocks")
async def list_field_flocks(
    farm_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    farm_ids = await _scoped_farm_ids(session, context)
    query = (
        select(Flock, PoultryHouse, Farm)
        .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
        .join(Farm, Farm.id == PoultryHouse.farm_id)
        .where(Flock.organization_id == context.organization_id, Farm.id.in_(farm_ids))
    )
    if farm_id is not None:
        query = query.where(Farm.id == farm_id)
    if status_filter is not None:
        query = query.where(Flock.status == status_filter)
    rows = list((await session.execute(query.order_by(Flock.placed_at.desc()))).all())
    result = []
    for flock, house, farm in rows:
        result.append(
            {
                **_serialize_flock(flock, house, farm),
                "metrics": await calculate_flock_metrics(session, flock),
            }
        )
    return result


@router.post("/flocks", status_code=status.HTTP_201_CREATED)
async def create_field_flock(
    payload: FlockCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    house, farm = await resolve_house_and_farm(session, context, payload.poultry_house_id)
    await ensure_no_active_flock(session, context.organization_id, house.id)
    flock = Flock(
        organization_id=context.organization_id,
        poultry_house_id=house.id,
        code=payload.code.strip(),
        production_type=payload.production_type,
        sex=payload.sex,
        genetic_line=payload.genetic_line,
        placed_at=payload.placed_at,
        placement_time=payload.placement_time,
        hatch_date=payload.hatch_date,
        expected_withdrawal_date=payload.expected_withdrawal_date,
        initial_bird_count=payload.initial_bird_count,
        received_bird_count=payload.received_bird_count,
        initial_average_weight_g=payload.initial_average_weight_g,
        initial_feed_stock_kg=payload.initial_feed_stock_kg,
        breeder_farm=payload.breeder_farm,
        breeder_flock=payload.breeder_flock,
        hatchery=payload.hatchery,
        source_location=payload.source_location,
        transport_reference=payload.transport_reference,
        driver_name=payload.driver_name,
        vehicle_description=payload.vehicle_description,
        vehicle_plate=payload.vehicle_plate,
        transport_mortality=payload.transport_mortality,
        litter_type=payload.litter_type,
        litter_condition=payload.litter_condition,
        schedule_template_code=payload.schedule_template_code or "BROILER_STANDARD_V1",
        calculation_profile_code=payload.calculation_profile_code or "ESTIMATED_FCR_V1",
        notes=payload.notes,
        status=payload.status,
        created_by=context.user_id,
    )
    session.add(flock)
    await session.flush()
    technician_id = (
        context.user_id
        if context.has_any_role("TECHNICIAN")
        else await _assigned_user_for_farm(
            session,
            organization_id=context.organization_id,
            farm_id=farm.id,
            role_code="TECHNICIAN",
        )
    )
    worker_id = await _assigned_user_for_farm(
        session,
        organization_id=context.organization_id,
        farm_id=farm.id,
        role_code="FARM_WORKER",
    )
    activities = await create_flock_schedule(
        session,
        flock=flock,
        team_id=farm.team_id,
        farm_id=farm.id,
        assigned_technician_id=technician_id,
        assigned_farm_worker_id=worker_id,
        created_by=context.user_id,
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="flock.created",
        entity_type="flock",
        entity_id=flock.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "code": flock.code,
            "farm_id": str(farm.id),
            "initial_bird_count": flock.initial_bird_count,
        },
    )
    await session.commit()
    return {"id": flock.id, "code": flock.code, "scheduled_activities": len(activities)}


@router.get("/flocks/{flock_id}")
async def field_flock_detail(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, house, farm = await resolve_flock_scope(session, context, flock_id)
    return {
        **_serialize_flock(flock, house, farm),
        "metrics": await calculate_flock_metrics(session, flock),
    }


@router.get("/flocks/{flock_id}/timeline")
async def field_flock_timeline(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[TimelineEvent]:
    return await flock_timeline(session, context, flock_id)


@router.get("/flocks/{flock_id}/weights")
async def list_weights(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_flock_scope(session, context, flock_id)
    rows = list(
        (
            await session.scalars(
                select(WeightMeasurement)
                .where(WeightMeasurement.flock_id == flock_id)
                .order_by(
                    WeightMeasurement.measurement_date.desc(), WeightMeasurement.measured_at.desc()
                )
            )
        ).all()
    )
    return [
        {
            "id": row.id,
            "measurement_date": row.measurement_date or row.measured_at.date(),
            "bird_age_days": row.bird_age_days,
            "average_weight_g": str(row.average_weight_g),
            "minimum_weight_g": str(row.minimum_weight_g)
            if row.minimum_weight_g is not None
            else None,
            "maximum_weight_g": str(row.maximum_weight_g)
            if row.maximum_weight_g is not None
            else None,
            "male_average_weight_g": str(row.male_average_weight_g)
            if row.male_average_weight_g is not None
            else None,
            "female_average_weight_g": str(row.female_average_weight_g)
            if row.female_average_weight_g is not None
            else None,
            "uniformity_percentage": str(row.uniformity_percentage)
            if row.uniformity_percentage is not None
            else None,
            "sample_size": row.sample_size,
            "method": row.method,
            "notes": row.notes,
            "source": row.source,
        }
        for row in rows
    ]


@router.post("/flocks/{flock_id}/weights", status_code=status.HTTP_201_CREATED)
async def create_weight(
    flock_id: uuid.UUID,
    payload: WeightCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, house, _farm = await resolve_flock_scope(session, context, flock_id)
    if payload.measurement_date < flock.placed_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A pesagem não pode ser anterior ao alojamento.",
        )
    row = WeightMeasurement(
        organization_id=context.organization_id,
        flock_id=flock.id,
        poultry_house_id=house.id,
        measurement_date=payload.measurement_date,
        bird_age_days=(payload.measurement_date - flock.placed_at).days,
        average_weight_g=payload.average_weight_g,
        minimum_weight_g=payload.minimum_weight_g,
        maximum_weight_g=payload.maximum_weight_g,
        male_average_weight_g=payload.male_average_weight_g,
        female_average_weight_g=payload.female_average_weight_g,
        uniformity_percentage=payload.uniformity_percentage,
        sample_size=payload.sample_size,
        method=payload.method,
        notes=payload.notes,
        source=payload.source,
        confirmation_status="CONFIRMED",
        measured_at=datetime.combine(payload.measurement_date, time(hour=12), tzinfo=UTC),
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    await session.execute(
        update(ScheduledActivity)
        .where(
            ScheduledActivity.flock_id == flock.id,
            ScheduledActivity.activity_type == "WEIGHING",
            ScheduledActivity.status == "PENDING",
            func.date(ScheduledActivity.due_at) <= payload.measurement_date,
        )
        .values(
            status="COMPLETED",
            completed_at=datetime.now(UTC),
            completion_notes="Concluída por registro de pesagem.",
        )
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="weight_measurement.created",
        entity_type="weight_measurement",
        entity_id=row.id,
        source=payload.source,
        correlation_id=request.state.correlation_id,
        after={
            "flock_id": str(flock.id),
            "average_weight_g": str(row.average_weight_g),
            "sample_size": row.sample_size,
        },
    )
    await session.commit()
    return {"id": row.id, "metrics": await calculate_flock_metrics(session, flock)}


@router.get("/silos")
async def list_silos(
    farm_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_farm_scope(session, context, farm_id)
    rows = list(
        (
            await session.scalars(
                select(Silo)
                .where(Silo.farm_id == farm_id, Silo.active.is_(True))
                .order_by(Silo.name)
            )
        ).all()
    )
    return [
        {
            "id": row.id,
            "name": row.name,
            "capacity_kg": str(row.capacity_kg) if row.capacity_kg is not None else None,
            "layer_count": row.layer_count,
            "poultry_house_id": row.poultry_house_id,
        }
        for row in rows
    ]


@router.post("/silos", status_code=status.HTTP_201_CREATED)
async def create_silo(
    payload: SiloCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    await resolve_farm_scope(session, context, payload.farm_id)
    row = Silo(
        organization_id=context.organization_id,
        farm_id=payload.farm_id,
        poultry_house_id=payload.poultry_house_id,
        name=payload.name.strip(),
        capacity_kg=payload.capacity_kg,
        layer_count=payload.layer_count,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="silo.created",
        entity_type="silo",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"farm_id": str(payload.farm_id), "name": row.name},
    )
    await session.commit()
    return {"id": row.id, "name": row.name}


@router.get("/flocks/{flock_id}/feed")
async def flock_feed_history(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, _farm = await resolve_flock_scope(session, context, flock_id)
    deliveries = list(
        (
            await session.execute(
                select(FeedDelivery, FeedType)
                .join(FeedType, FeedType.id == FeedDelivery.feed_type_id)
                .where(FeedDelivery.flock_id == flock_id)
                .order_by(FeedDelivery.delivered_at.desc(), FeedDelivery.scheduled_for.desc())
            )
        ).all()
    )
    stocks = list(
        (
            await session.execute(
                select(FeedStockSnapshot, FeedType, Silo)
                .join(FeedType, FeedType.id == FeedStockSnapshot.feed_type_id)
                .join(Silo, Silo.id == FeedStockSnapshot.silo_id)
                .where(FeedStockSnapshot.flock_id == flock_id)
                .order_by(FeedStockSnapshot.measured_at.desc())
            )
        ).all()
    )
    requests = list(
        (
            await session.execute(
                select(FeedRequest, FeedType)
                .join(FeedType, FeedType.id == FeedRequest.feed_type_id)
                .where(FeedRequest.flock_id == flock_id)
                .order_by(FeedRequest.created_at.desc())
            )
        ).all()
    )
    return {
        "metrics": await calculate_flock_metrics(session, flock),
        "deliveries": [
            {
                "id": row.id,
                "feed_type": feed_type.name,
                "quantity_kg": str(row.quantity_kg),
                "scheduled_for": row.scheduled_for,
                "delivered_at": row.delivered_at,
                "status": row.status,
                "document_reference": row.document_reference,
                "notes": row.notes,
            }
            for row, feed_type in deliveries
        ],
        "stocks": [
            {
                "id": row.id,
                "silo_id": silo.id,
                "silo_name": silo.name,
                "feed_type": feed_type.name,
                "quantity_kg": str(row.quantity_kg),
                "level_index": row.level_index,
                "fill_percentage": str(row.fill_percentage)
                if row.fill_percentage is not None
                else None,
                "layer_count": silo.layer_count,
                "measured_at": row.measured_at,
                "measurement_method": row.measurement_method,
                "data_quality": row.data_quality,
                "notes": row.notes,
            }
            for row, feed_type, silo in stocks
        ],
        "requests": [
            {
                "id": row.id,
                "feed_type": feed_type.name,
                "requested_quantity_kg": str(row.requested_quantity_kg),
                "current_stock_kg": str(row.current_stock_kg)
                if row.current_stock_kg is not None
                else None,
                "desired_delivery_date": row.desired_delivery_date,
                "urgency": row.urgency,
                "status": row.status,
                "reason": row.reason,
                "created_at": row.created_at,
            }
            for row, feed_type in requests
        ],
    }


@router.post("/flocks/{flock_id}/feed/deliveries", status_code=status.HTTP_201_CREATED)
async def create_feed_delivery(
    flock_id: uuid.UUID,
    payload: FeedDeliveryCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, farm = await resolve_flock_scope(session, context, flock_id)
    feed_type = await session.scalar(
        select(FeedType).where(
            FeedType.id == payload.feed_type_id, FeedType.organization_id == context.organization_id
        )
    )
    if feed_type is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ração não encontrado."
        )
    row = FeedDelivery(
        organization_id=context.organization_id,
        farm_id=farm.id,
        flock_id=flock.id,
        silo_id=payload.silo_id,
        feed_type_id=feed_type.id,
        quantity_kg=payload.quantity_kg,
        scheduled_for=payload.delivered_at,
        delivered_at=payload.delivered_at,
        status="DELIVERED",
        source_reference=payload.source_reference,
        document_reference=payload.document_reference,
        notes=payload.notes,
        received_by=context.user_id,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="feed_delivery.created",
        entity_type="feed_delivery",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "flock_id": str(flock.id),
            "quantity_kg": str(row.quantity_kg),
            "feed_type": feed_type.name,
        },
    )
    await session.commit()
    return {"id": row.id, "metrics": await calculate_flock_metrics(session, flock)}


@router.post("/flocks/{flock_id}/feed/stock", status_code=status.HTTP_201_CREATED)
async def create_feed_stock(
    flock_id: uuid.UUID,
    payload: FeedStockCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, farm = await resolve_flock_scope(session, context, flock_id)
    silo = await session.scalar(
        select(Silo).where(
            Silo.id == payload.silo_id,
            Silo.farm_id == farm.id,
            Silo.organization_id == context.organization_id,
        )
    )
    if silo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Silo não encontrado para a granja."
        )
    feed_type = await session.scalar(
        select(FeedType).where(
            FeedType.id == payload.feed_type_id, FeedType.organization_id == context.organization_id
        )
    )
    if feed_type is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ração não encontrado."
        )
    fill_percentage: Decimal | None = None
    quantity_kg = payload.quantity_kg
    if payload.level_index is not None:
        if payload.level_index > silo.layer_count:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"O silo possui {silo.layer_count} camadas cadastradas.",
            )
        fill_percentage = Decimal(payload.level_index) * Decimal(100) / Decimal(silo.layer_count)
        if quantity_kg is None:
            if silo.capacity_kg is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Cadastre a capacidade do silo para estimar o peso pelas camadas.",
                )
            quantity_kg = silo.capacity_kg * fill_percentage / Decimal(100)
    if quantity_kg is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe o peso aproximado ou a camada atual do silo.",
        )
    if fill_percentage is None and silo.capacity_kg:
        fill_percentage = min(Decimal(100), quantity_kg * Decimal(100) / silo.capacity_kg)
    data_quality = (
        "CONFIRMED" if payload.measurement_method in {"MEASURED", "SENSOR"} else "ESTIMATED"
    )
    row = FeedStockSnapshot(
        organization_id=context.organization_id,
        farm_id=farm.id,
        flock_id=flock.id,
        silo_id=silo.id,
        feed_type_id=feed_type.id,
        quantity_kg=quantity_kg,
        level_index=payload.level_index,
        fill_percentage=fill_percentage,
        measured_at=payload.measured_at,
        measurement_method=payload.measurement_method,
        data_quality=data_quality,
        notes=payload.notes,
        source=payload.source,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="feed_stock.created",
        entity_type="feed_stock_snapshot",
        entity_id=row.id,
        source=payload.source,
        correlation_id=request.state.correlation_id,
        after={
            "flock_id": str(flock.id),
            "quantity_kg": str(row.quantity_kg),
            "data_quality": data_quality,
        },
    )
    await session.commit()
    return {"id": row.id, "metrics": await calculate_flock_metrics(session, flock)}


@router.post("/flocks/{flock_id}/feed/requests", status_code=status.HTTP_201_CREATED)
async def create_feed_request(
    flock_id: uuid.UUID,
    payload: FeedRequestCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, farm = await resolve_flock_scope(session, context, flock_id)
    feed_type = await session.scalar(
        select(FeedType).where(
            FeedType.id == payload.feed_type_id, FeedType.organization_id == context.organization_id
        )
    )
    if feed_type is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ração não encontrado."
        )
    row = FeedRequest(
        organization_id=context.organization_id,
        farm_id=farm.id,
        flock_id=flock.id,
        silo_id=payload.silo_id,
        feed_type_id=feed_type.id,
        requested_quantity_kg=payload.requested_quantity_kg,
        current_stock_kg=payload.current_stock_kg,
        desired_delivery_date=payload.desired_delivery_date,
        urgency=payload.urgency,
        reason=payload.reason,
        status="SUBMITTED",
        requested_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    session.add(
        FeedRequestStatusHistory(
            organization_id=context.organization_id,
            feed_request_id=row.id,
            previous_status=None,
            new_status="SUBMITTED",
            note=payload.reason,
            created_by=context.user_id,
        )
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="feed_request.created",
        entity_type="feed_request",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "flock_id": str(flock.id),
            "quantity_kg": str(row.requested_quantity_kg),
            "urgency": row.urgency,
        },
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.patch("/feed/requests/{request_id}")
async def update_feed_request(
    request_id: uuid.UUID,
    payload: FeedRequestStatusUpdate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    row = await session.scalar(
        select(FeedRequest).where(
            FeedRequest.id == request_id, FeedRequest.organization_id == context.organization_id
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Solicitação não encontrada."
        )
    await resolve_farm_scope(session, context, row.farm_id)
    previous = row.status
    record_request_status(
        session,
        request=row,
        new_status=payload.status,
        note=payload.note,
        actor_user_id=context.user_id,
    )
    if payload.linked_delivery_id is not None:
        row.linked_delivery_id = payload.linked_delivery_id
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


@router.get("/flocks/{flock_id}/activities")
async def list_activities(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_flock_scope(session, context, flock_id)
    rows = list(
        (
            await session.scalars(
                select(ScheduledActivity)
                .where(ScheduledActivity.flock_id == flock_id)
                .order_by(ScheduledActivity.due_at)
            )
        ).all()
    )
    return [
        {
            "id": row.id,
            "activity_type": row.activity_type,
            "title": row.title,
            "description": row.description,
            "due_at": row.due_at,
            "assigned_to": row.assigned_to,
            "status": row.status,
            "priority": row.priority,
            "execution_role": row.execution_role,
            "all_day": row.all_day,
            "completed_at": row.completed_at,
            "completion_notes": row.completion_notes,
        }
        for row in rows
    ]


@router.post("/flocks/{flock_id}/activities", status_code=status.HTTP_201_CREATED)
async def create_activity(
    flock_id: uuid.UUID,
    payload: ActivityCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, farm = await resolve_flock_scope(session, context, flock_id)
    row = ScheduledActivity(
        organization_id=context.organization_id,
        team_id=farm.team_id,
        farm_id=farm.id,
        flock_id=flock.id,
        activity_type=payload.activity_type.upper(),
        title=payload.title,
        description=payload.description,
        due_at=payload.due_at,
        assigned_to=payload.assigned_to or context.user_id,
        status="PENDING",
        priority=payload.priority,
        execution_role=payload.execution_role,
        all_day=payload.all_day,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="scheduled_activity.created",
        entity_type="scheduled_activity",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"flock_id": str(flock.id), "title": row.title, "due_at": row.due_at.isoformat()},
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.post("/activities/{activity_id}/complete")
async def complete_activity(
    activity_id: uuid.UUID,
    payload: ActivityComplete,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    row = await session.scalar(
        select(ScheduledActivity).where(
            ScheduledActivity.id == activity_id,
            ScheduledActivity.organization_id == context.organization_id,
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Atividade não encontrada."
        )
    await resolve_farm_scope(session, context, row.farm_id)
    is_executor = (
        context.has_any_role("ADMIN")
        or (
            row.execution_role == "FARM_WORKER"
            and context.has_any_role("FARM_WORKER")
            and row.assigned_to in {None, context.user_id}
        )
        or (
            row.execution_role == "TECHNICIAN"
            and context.has_any_role("TECHNICIAN")
            and row.assigned_to in {None, context.user_id}
        )
    )
    if not is_executor:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Somente o responsável pela atividade pode concluí-la.",
        )
    previous = row.status
    previous_due_at = row.due_at
    previous_priority = row.priority
    row.status = "COMPLETED"
    row.completed_at = datetime.now(UTC)
    row.completion_notes = payload.completion_notes
    session.add(
        ScheduledActivityHistory(
            organization_id=context.organization_id,
            activity_id=row.id,
            previous_status=previous,
            new_status=row.status,
            previous_due_at=previous_due_at,
            new_due_at=row.due_at,
            previous_priority=previous_priority,
            new_priority=row.priority,
            reason=payload.completion_notes or "Atividade concluída.",
            changed_by=context.user_id,
        )
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="scheduled_activity.completed",
        entity_type="scheduled_activity",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": previous},
        after={"status": row.status},
        reason=payload.completion_notes,
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.get("/flocks/{flock_id}/diary")
async def list_diary(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_flock_scope(session, context, flock_id)
    rows = list(
        (
            await session.scalars(
                select(TechnicalDiaryEntry)
                .where(TechnicalDiaryEntry.flock_id == flock_id)
                .order_by(TechnicalDiaryEntry.created_at.desc())
            )
        ).all()
    )
    return [
        {
            "id": row.id,
            "entry_type": row.entry_type,
            "description": row.description,
            "findings": row.findings,
            "actions_taken": row.actions_taken,
            "next_follow_up_at": row.next_follow_up_at,
            "visibility": row.visibility,
            "created_at": row.created_at,
            "technician_id": row.technician_id,
        }
        for row in rows
    ]


@router.post("/flocks/{flock_id}/diary", status_code=status.HTTP_201_CREATED)
async def create_diary_entry(
    flock_id: uuid.UUID,
    payload: DiaryEntryCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, farm = await resolve_flock_scope(session, context, flock_id)
    row = TechnicalDiaryEntry(
        organization_id=context.organization_id,
        farm_id=farm.id,
        flock_id=flock.id,
        technician_id=context.user_id,
        entry_type=payload.entry_type,
        description=payload.description,
        findings=payload.findings,
        actions_taken=payload.actions_taken,
        next_follow_up_at=payload.next_follow_up_at,
        occurrence_id=payload.occurrence_id,
        activity_id=payload.activity_id,
        visibility=payload.visibility,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    if payload.next_follow_up_at is not None:
        session.add(
            ScheduledActivity(
                organization_id=context.organization_id,
                team_id=farm.team_id,
                farm_id=farm.id,
                flock_id=flock.id,
                activity_type="FOLLOW_UP",
                title="Retorno técnico",
                description=payload.actions_taken or payload.description,
                due_at=payload.next_follow_up_at,
                assigned_to=context.user_id,
                status="PENDING",
                priority="NORMAL",
                execution_role="TECHNICIAN",
                all_day=False,
                created_by=context.user_id,
            )
        )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="technical_diary.created",
        entity_type="technical_diary_entry",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"flock_id": str(flock.id), "entry_type": row.entry_type},
    )
    await session.commit()
    return {"id": row.id}


@router.get("/flocks/{flock_id}/necropsies")
async def list_necropsies(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_flock_scope(session, context, flock_id)
    rows = list(
        (
            await session.scalars(
                select(Necropsy)
                .where(Necropsy.flock_id == flock_id)
                .order_by(Necropsy.occurred_at.desc())
            )
        ).all()
    )
    result = []
    for row in rows:
        findings = list(
            (
                await session.scalars(
                    select(NecropsyFinding).where(NecropsyFinding.necropsy_id == row.id)
                )
            ).all()
        )
        result.append(
            {
                "id": row.id,
                "occurred_at": row.occurred_at,
                "bird_age_days": row.bird_age_days,
                "reason": row.reason,
                "birds_evaluated": row.birds_evaluated,
                "technical_conclusion": row.technical_conclusion,
                "samples_collected": row.samples_collected,
                "recommended_follow_up": row.recommended_follow_up,
                "next_review_at": row.next_review_at,
                "responsible_user_id": row.responsible_user_id,
                "findings": [
                    {
                        "id": finding.id,
                        "category": finding.category,
                        "description": finding.description,
                        "severity": finding.severity,
                    }
                    for finding in findings
                ],
            }
        )
    return result


@router.post("/flocks/{flock_id}/necropsies", status_code=status.HTTP_201_CREATED)
async def create_necropsy(
    flock_id: uuid.UUID,
    payload: NecropsyCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, farm = await resolve_flock_scope(session, context, flock_id)
    row = Necropsy(
        organization_id=context.organization_id,
        farm_id=farm.id,
        flock_id=flock.id,
        visit_id=payload.visit_id,
        activity_id=payload.activity_id,
        occurred_at=payload.occurred_at,
        bird_age_days=max(0, (payload.occurred_at.date() - flock.placed_at).days),
        reason=payload.reason,
        birds_evaluated=payload.birds_evaluated,
        technical_conclusion=payload.technical_conclusion,
        samples_collected=payload.samples_collected,
        recommended_follow_up=payload.recommended_follow_up,
        next_review_at=payload.next_review_at,
        responsible_user_id=payload.responsible_user_id or context.user_id,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    for finding in payload.findings:
        session.add(
            NecropsyFinding(
                organization_id=context.organization_id,
                necropsy_id=row.id,
                category=finding.category,
                description=finding.description,
                severity=finding.severity,
                created_by=context.user_id,
            )
        )
    if payload.activity_id is not None:
        activity = await session.get(ScheduledActivity, payload.activity_id)
        if activity is not None and activity.organization_id == context.organization_id:
            activity.status = "COMPLETED"
            activity.completed_at = datetime.now(UTC)
            activity.completion_notes = "Concluída pelo registro de necropsia."
    if payload.next_review_at is not None:
        session.add(
            ScheduledActivity(
                organization_id=context.organization_id,
                team_id=farm.team_id,
                farm_id=farm.id,
                flock_id=flock.id,
                activity_type="NECROPSY_FOLLOW_UP",
                title="Revisão após necropsia",
                description=payload.recommended_follow_up,
                due_at=payload.next_review_at,
                assigned_to=payload.responsible_user_id or context.user_id,
                status="PENDING",
                priority="HIGH",
                execution_role="TECHNICIAN",
                all_day=False,
                created_by=context.user_id,
            )
        )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="necropsy.created",
        entity_type="necropsy",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "flock_id": str(flock.id),
            "reason": row.reason,
            "birds_evaluated": row.birds_evaluated,
        },
    )
    await session.commit()
    return {"id": row.id}


@router.post("/flocks/{flock_id}/medications", status_code=status.HTTP_201_CREATED)
async def create_medication(
    flock_id: uuid.UUID,
    payload: MedicationCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    await resolve_flock_scope(session, context, flock_id)
    responsible = await session.scalar(
        select(User).where(
            User.id == payload.responsible_user_id,
            User.organization_id == context.organization_id,
            User.active.is_(True),
        )
    )
    if responsible is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Profissional responsável não encontrado."
        )
    row = MedicationRecord(
        organization_id=context.organization_id,
        flock_id=flock_id,
        necropsy_id=payload.necropsy_id,
        responsible_user_id=payload.responsible_user_id,
        reason=payload.reason,
        product=payload.product,
        dose=payload.dose,
        dose_unit=payload.dose_unit,
        administration_route=payload.administration_route,
        start_date=payload.start_date,
        end_date=payload.end_date,
        withdrawal_period_days=payload.withdrawal_period_days,
        status="PLANNED",
        supporting_document=payload.supporting_document,
        notes=payload.notes,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="medication_record.created",
        entity_type="medication_record",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "flock_id": str(flock_id),
            "product": row.product,
            "responsible_user_id": str(row.responsible_user_id),
        },
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.get("/flocks/{flock_id}/swabs")
async def list_swabs(
    flock_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    await resolve_flock_scope(session, context, flock_id)
    rows = list(
        (
            await session.scalars(
                select(SwabCollection)
                .where(SwabCollection.flock_id == flock_id)
                .order_by(SwabCollection.scheduled_for)
            )
        ).all()
    )
    return [
        {
            "id": row.id,
            "scheduled_for": row.scheduled_for,
            "collected_at": row.collected_at,
            "collection_type": row.collection_type,
            "sample_count": row.sample_count,
            "laboratory": row.laboratory,
            "protocol_reference": row.protocol_reference,
            "status": row.status,
            "result_reference": row.result_reference,
            "notes": row.notes,
            "responsible_user_id": row.responsible_user_id,
        }
        for row in rows
    ]


@router.post("/flocks/{flock_id}/swabs", status_code=status.HTTP_201_CREATED)
async def create_swab(
    flock_id: uuid.UUID,
    payload: SwabCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, farm = await resolve_flock_scope(session, context, flock_id)
    row = SwabCollection(
        organization_id=context.organization_id,
        farm_id=farm.id,
        flock_id=flock.id,
        activity_id=payload.activity_id,
        scheduled_for=payload.scheduled_for,
        collection_type=payload.collection_type,
        sample_count=payload.sample_count,
        laboratory=payload.laboratory,
        protocol_reference=payload.protocol_reference,
        status="SCHEDULED",
        notes=payload.notes,
        responsible_user_id=payload.responsible_user_id or context.user_id,
        created_by=context.user_id,
    )
    session.add(row)
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="swab_collection.scheduled",
        entity_type="swab_collection",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"flock_id": str(flock.id), "scheduled_for": row.scheduled_for.isoformat()},
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.post("/swabs/{swab_id}/complete")
async def complete_swab(
    swab_id: uuid.UUID,
    payload: SwabComplete,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    row = await session.scalar(
        select(SwabCollection).where(
            SwabCollection.id == swab_id, SwabCollection.organization_id == context.organization_id
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coleta não encontrada.")
    await resolve_farm_scope(session, context, row.farm_id)
    row.collected_at = payload.collected_at
    row.sample_count = payload.sample_count or row.sample_count
    row.laboratory = payload.laboratory or row.laboratory
    row.result_reference = payload.result_reference
    row.notes = payload.notes or row.notes
    row.status = "COMPLETED"
    if row.activity_id is not None:
        activity = await session.get(ScheduledActivity, row.activity_id)
        if activity is not None:
            activity.status = "COMPLETED"
            activity.completed_at = datetime.now(UTC)
            activity.completion_notes = "Concluída pelo registro da coleta."
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="swab_collection.completed",
        entity_type="swab_collection",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"status": row.status, "collected_at": row.collected_at.isoformat()},
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.post("/flocks/{flock_id}/withdrawals", status_code=status.HTTP_201_CREATED)
async def create_withdrawal(
    flock_id: uuid.UUID,
    payload: WithdrawalCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, _farm = await resolve_flock_scope(session, context, flock_id)
    metrics = await calculate_flock_metrics(session, flock)
    if payload.bird_count > int(metrics["estimated_live_birds"]):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A retirada não pode exceder as aves vivas estimadas.",
        )
    row = FlockWithdrawal(
        organization_id=context.organization_id,
        flock_id=flock.id,
        withdrawal_type=payload.withdrawal_type,
        occurred_at=payload.occurred_at,
        bird_count=payload.bird_count,
        average_weight_g=payload.average_weight_g,
        destination=payload.destination,
        document_reference=payload.document_reference,
        notes=payload.notes,
        created_by=context.user_id,
    )
    session.add(row)
    flock.status = "CLOSING" if payload.withdrawal_type == "FINAL" else "PARTIAL_WITHDRAWAL"
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="flock_withdrawal.created",
        entity_type="flock_withdrawal",
        entity_id=row.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "flock_id": str(flock.id),
            "bird_count": row.bird_count,
            "withdrawal_type": row.withdrawal_type,
        },
    )
    await session.commit()
    return {"id": row.id, "flock_status": flock.status}


@router.post("/flocks/{flock_id}/closeout", status_code=status.HTTP_201_CREATED)
async def closeout_flock(
    flock_id: uuid.UUID,
    payload: CloseoutCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    flock, _house, _farm = await resolve_flock_scope(session, context, flock_id)
    existing = await session.scalar(select(FlockCloseout).where(FlockCloseout.flock_id == flock.id))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="O lote já possui fechamento."
        )
    metrics = await calculate_flock_metrics(session, flock, reference_date=payload.closed_on)
    row = FlockCloseout(
        organization_id=context.organization_id,
        flock_id=flock.id,
        closed_on=payload.closed_on,
        final_bird_count=int(metrics["estimated_live_birds"]),
        cumulative_mortality=int(metrics["cumulative_mortality"]),
        cumulative_culls=int(metrics["cumulative_culls"]),
        mortality_percentage=Decimal(str(metrics["mortality_percentage"] or "0")),
        viability_percentage=(
            Decimal(100)
            - Decimal(str(metrics["mortality_percentage"] or "0"))
            - (
                Decimal(int(metrics["cumulative_culls"]))
                * Decimal(100)
                / Decimal(flock.initial_bird_count)
            )
        ),
        final_average_weight_g=Decimal(str(metrics["latest_weight_g"]))
        if metrics["latest_weight_g"] is not None
        else None,
        accumulated_feed_kg=Decimal(str(metrics["estimated_feed_consumed_kg"]))
        if metrics["estimated_feed_consumed_kg"] is not None
        else None,
        apparent_feed_conversion=Decimal(str(metrics["apparent_feed_conversion"]))
        if metrics["apparent_feed_conversion"] is not None
        else None,
        calculation_profile_code=flock.calculation_profile_code,
        notes=payload.notes,
        confirmed_by=context.user_id,
    )
    session.add(row)
    flock.status = "CLOSED"
    flock.closed_at = payload.closed_on
    await session.flush()
    period = await create_inter_flock_period(
        session,
        flock=flock,
        expected_next_placement=payload.expected_next_placement,
        created_by=context.user_id,
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="flock.closed",
        entity_type="flock",
        entity_id=flock.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": "CLOSING"},
        after={
            "status": flock.status,
            "closed_on": payload.closed_on.isoformat(),
            "inter_flock_period_id": str(period.id),
        },
    )
    await session.commit()
    return {"id": row.id, "flock_status": flock.status, "inter_flock_period_id": period.id}


@router.get("/inter-flock/{period_id}")
async def inter_flock_detail(
    period_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    period = await session.scalar(
        select(InterFlockPeriod).where(
            InterFlockPeriod.id == period_id,
            InterFlockPeriod.organization_id == context.organization_id,
        )
    )
    if period is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Período entre lotes não encontrado."
        )
    house = await session.get(PoultryHouse, period.poultry_house_id)
    if house is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aviário não encontrado.")
    await resolve_farm_scope(session, context, house.farm_id)
    tasks = list(
        (
            await session.scalars(
                select(InterFlockTask)
                .where(InterFlockTask.inter_flock_period_id == period.id)
                .order_by(InterFlockTask.due_on, InterFlockTask.created_at)
            )
        ).all()
    )
    return {
        "id": period.id,
        "poultry_house_id": period.poultry_house_id,
        "previous_flock_id": period.previous_flock_id,
        "started_on": period.started_on,
        "expected_next_placement": period.expected_next_placement,
        "released_at": period.released_at,
        "status": period.status,
        "tasks": [
            {
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "due_on": task.due_on,
                "status": task.status,
                "completed_at": task.completed_at,
                "completion_notes": task.completion_notes,
            }
            for task in tasks
        ],
    }


@router.post("/inter-flock/tasks/{task_id}/complete")
async def complete_inter_flock_task(
    task_id: uuid.UUID,
    payload: InterFlockTaskComplete,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    task = await session.scalar(
        select(InterFlockTask).where(
            InterFlockTask.id == task_id, InterFlockTask.organization_id == context.organization_id
        )
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tarefa não encontrada.")
    period = await session.get(InterFlockPeriod, task.inter_flock_period_id)
    if period is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Período entre lotes não encontrado."
        )
    house = await session.get(PoultryHouse, period.poultry_house_id)
    if house is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aviário não encontrado.")
    await resolve_farm_scope(session, context, house.farm_id)
    task.status = "COMPLETED"
    task.completed_at = datetime.now(UTC)
    task.completion_notes = payload.completion_notes
    remaining = int(
        await session.scalar(
            select(func.count(InterFlockTask.id)).where(
                InterFlockTask.inter_flock_period_id == period.id,
                InterFlockTask.id != task.id,
                InterFlockTask.status != "COMPLETED",
            )
        )
        or 0
    )
    if remaining == 0:
        period.status = "READY_FOR_REVIEW"
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="inter_flock_task.completed",
        entity_type="inter_flock_task",
        entity_id=task.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"status": task.status, "period_status": period.status},
        reason=payload.completion_notes,
    )
    await session.commit()
    return {"id": task.id, "status": task.status, "period_status": period.status}
