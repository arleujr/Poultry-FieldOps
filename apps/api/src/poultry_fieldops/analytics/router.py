from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.service import scoped_farms_query
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context
from poultry_fieldops.models import Alert, DailyRecord, Farm, Flock, Occurrence, PoultryHouse

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard")
async def dashboard(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    today = date.today()
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    flock_ids = list(
        (
            await session.scalars(
                select(Flock.id)
                .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .where(Flock.status == "ACTIVE", PoultryHouse.farm_id.in_(farm_ids))
            )
        ).all()
    )
    record_totals = (
        await session.execute(
            select(
                func.count(DailyRecord.id),
                func.sum(DailyRecord.mortality_count),
                func.sum(DailyRecord.cull_count),
            ).where(
                DailyRecord.flock_id.in_(flock_ids),
                DailyRecord.record_date == today,
                DailyRecord.confirmation_status == "CONFIRMED",
            )
        )
    ).one()
    received_records = int(record_totals[0] or 0)
    open_alerts = int(
        await session.scalar(
            select(func.count(Alert.id)).where(Alert.farm_id.in_(farm_ids), Alert.status == "OPEN")
        )
        or 0
    )
    critical_alerts = int(
        await session.scalar(
            select(func.count(Alert.id)).where(
                Alert.farm_id.in_(farm_ids), Alert.status == "OPEN", Alert.severity == "CRITICAL"
            )
        )
        or 0
    )
    open_occurrences = int(
        await session.scalar(
            select(func.count(Occurrence.id)).where(
                Occurrence.farm_id.in_(farm_ids), Occurrence.status.not_in(["RESOLVED", "CLOSED"])
            )
        )
        or 0
    )
    return {
        "as_of": today,
        "scope": {
            "organization_id": context.organization_id,
            "team_id": context.team_id,
            "farm_count": len(farm_ids),
            "active_flock_count": len(flock_ids),
        },
        "records": {
            "received": received_records,
            "pending": max(0, len(flock_ids) - received_records),
        },
        "mortality_count": int(record_totals[1]) if record_totals[1] is not None else None,
        "cull_count": int(record_totals[2]) if record_totals[2] is not None else None,
        "open_alerts": open_alerts,
        "critical_alerts": critical_alerts,
        "open_occurrences": open_occurrences,
    }


@router.get("/trends")
async def trends(
    days: int = Query(default=7, ge=1, le=30),
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    today = date.today()
    start_date = today - timedelta(days=days - 1)
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    flock_ids = list(
        (
            await session.scalars(
                select(Flock.id)
                .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .where(Flock.status == "ACTIVE", PoultryHouse.farm_id.in_(farm_ids))
            )
        ).all()
    )
    rows = (
        await session.execute(
            select(
                DailyRecord.record_date,
                func.count(DailyRecord.id),
                func.sum(DailyRecord.mortality_count),
                func.sum(DailyRecord.cull_count),
            )
            .where(
                DailyRecord.flock_id.in_(flock_ids),
                DailyRecord.record_date >= start_date,
                DailyRecord.record_date <= today,
                DailyRecord.confirmation_status == "CONFIRMED",
            )
            .group_by(DailyRecord.record_date)
            .order_by(DailyRecord.record_date)
        )
    ).all()
    by_date = {row[0]: row for row in rows}
    points: list[dict[str, object]] = []
    for offset in range(days):
        current_date = start_date + timedelta(days=offset)
        row = by_date.get(current_date)
        points.append(
            {
                "date": current_date,
                "record_count": int(row[1]) if row is not None else 0,
                "mortality_count": (
                    int(row[2]) if row is not None and row[2] is not None else None
                ),
                "cull_count": int(row[3]) if row is not None and row[3] is not None else None,
            }
        )
    return {"start_date": start_date, "end_date": today, "points": points}
