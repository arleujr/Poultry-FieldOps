from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import Select, case, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import (
    Farm,
    Flock,
    PoultryHouse,
    ScheduledActivity,
    ScheduledActivityHistory,
    User,
)


def _user_zone(timezone_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def utc_period(start_date: date, end_date: date, timezone_name: str) -> tuple[datetime, datetime]:
    zone = _user_zone(timezone_name)
    start_local = datetime.combine(start_date, time.min, tzinfo=zone)
    end_local = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=zone)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def scoped_activity_query(context: AuthContext) -> Select[tuple[ScheduledActivity]]:
    query = select(ScheduledActivity).where(
        ScheduledActivity.organization_id == context.organization_id
    )
    if context.has_any_role("ADMIN"):
        return query
    if context.has_any_role("MANAGER"):
        if context.team_id is None:
            return query.where(ScheduledActivity.id.is_(None))
        return query.where(ScheduledActivity.team_id == context.team_id)
    if not context.farm_ids:
        return query.where(ScheduledActivity.id.is_(None))
    query = query.where(ScheduledActivity.farm_id.in_(list(context.farm_ids)))
    if context.has_any_role("FARM_WORKER") and not context.has_any_role("TECHNICIAN"):
        query = query.where(
            or_(
                ScheduledActivity.assigned_to == context.user_id,
                ScheduledActivity.assigned_to.is_(None),
            )
        )
    return query


async def agenda_payload(
    session: AsyncSession,
    *,
    context: AuthContext,
    start_date: date,
    end_date: date,
    timezone_name: str,
    status_filter: str | None,
    activity_type: str | None,
    farm_id: uuid.UUID | None,
    assigned_to: uuid.UUID | None,
    include_completed: bool,
    limit: int,
) -> dict[str, object]:
    start_utc, end_utc = utc_period(start_date, end_date, timezone_name)
    query = scoped_activity_query(context).where(
        ScheduledActivity.due_at >= start_utc,
        ScheduledActivity.due_at < end_utc,
    )
    if status_filter:
        query = query.where(ScheduledActivity.status == status_filter.upper())
    elif not include_completed:
        query = query.where(ScheduledActivity.status != "COMPLETED")
    if activity_type:
        query = query.where(ScheduledActivity.activity_type == activity_type.upper())
    if farm_id:
        query = query.where(ScheduledActivity.farm_id == farm_id)
    if assigned_to:
        if not context.has_any_role("ADMIN", "MANAGER") and assigned_to != context.user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado.")
        query = query.where(ScheduledActivity.assigned_to == assigned_to)

    assigned_user = aliased(User)
    rows = list(
        (
            await session.execute(
                query.with_only_columns(
                    ScheduledActivity,
                    Farm.name.label("farm_name"),
                    PoultryHouse.name.label("poultry_house_name"),
                    Flock.code.label("flock_code"),
                    assigned_user.full_name.label("assigned_to_name"),
                )
                .join(Farm, Farm.id == ScheduledActivity.farm_id)
                .outerjoin(Flock, Flock.id == ScheduledActivity.flock_id)
                .outerjoin(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .outerjoin(assigned_user, assigned_user.id == ScheduledActivity.assigned_to)
                .order_by(
                    ScheduledActivity.due_at,
                    case(
                        (ScheduledActivity.priority == "URGENT", 4),
                        (ScheduledActivity.priority == "HIGH", 3),
                        (ScheduledActivity.priority == "NORMAL", 2),
                        else_=1,
                    ).desc(),
                    ScheduledActivity.created_at,
                )
                .limit(limit)
            )
        ).all()
    )

    zone = _user_zone(timezone_name)
    now_utc = datetime.now(UTC)
    today_local = now_utc.astimezone(zone).date()
    items: list[dict[str, object]] = []
    for activity, farm_name, house_name, flock_code, assigned_name in rows:
        due_at_utc = as_utc(activity.due_at)
        due_local = due_at_utc.astimezone(zone)
        is_overdue = activity.status in {"PENDING", "IN_PROGRESS"} and (
            due_local.date() < today_local if activity.all_day else due_at_utc < now_utc
        )
        can_manage = context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN")
        can_complete = (
            context.has_any_role("ADMIN")
            or (
                activity.execution_role == "FARM_WORKER"
                and context.has_any_role("FARM_WORKER")
                and activity.assigned_to in {None, context.user_id}
            )
            or (
                activity.execution_role == "TECHNICIAN"
                and context.has_any_role("TECHNICIAN")
                and activity.assigned_to in {None, context.user_id}
            )
        )
        items.append(
            {
                "id": activity.id,
                "farm_id": activity.farm_id,
                "farm_name": farm_name,
                "poultry_house_name": house_name,
                "flock_id": activity.flock_id,
                "flock_code": flock_code,
                "activity_type": activity.activity_type,
                "title": activity.title,
                "description": activity.description,
                "due_at": activity.due_at,
                "due_local": due_local.isoformat(),
                "assigned_to": activity.assigned_to,
                "assigned_to_name": assigned_name,
                "status": activity.status,
                "priority": activity.priority,
                "execution_role": activity.execution_role,
                "all_day": activity.all_day,
                "overdue": is_overdue,
                "completion_notes": activity.completion_notes,
                "can_complete": can_complete,
                "can_manage": can_manage,
            }
        )

    summary = {
        "total": len(items),
        "overdue": sum(1 for item in items if item["overdue"]),
        "due_today": sum(
            1
            for item in items
            if datetime.fromisoformat(str(item["due_local"])).date() == today_local
            and item["status"] not in {"COMPLETED", "CANCELLED"}
        ),
        "urgent": sum(
            1
            for item in items
            if item["priority"] == "URGENT" and item["status"] not in {"COMPLETED", "CANCELLED"}
        ),
        "completed": sum(1 for item in items if item["status"] == "COMPLETED"),
    }
    return {
        "period": {
            "start_date": start_date,
            "end_date": end_date,
            "timezone": timezone_name,
        },
        "summary": summary,
        "items": items,
    }


async def resolve_activity(
    session: AsyncSession,
    *,
    context: AuthContext,
    activity_id: uuid.UUID,
) -> ScheduledActivity:
    activity = await session.scalar(
        scoped_activity_query(context).where(ScheduledActivity.id == activity_id)
    )
    if activity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Atividade não encontrada."
        )
    return activity


async def activity_history_payload(
    session: AsyncSession,
    *,
    activity: ScheduledActivity,
) -> list[dict[str, object]]:
    changed_user = aliased(User)
    rows = list(
        (
            await session.execute(
                select(ScheduledActivityHistory, changed_user.full_name)
                .outerjoin(changed_user, changed_user.id == ScheduledActivityHistory.changed_by)
                .where(ScheduledActivityHistory.activity_id == activity.id)
                .order_by(ScheduledActivityHistory.created_at.desc())
            )
        ).all()
    )
    return [
        {
            "id": history.id,
            "previous_status": history.previous_status,
            "new_status": history.new_status,
            "previous_due_at": history.previous_due_at,
            "new_due_at": history.new_due_at,
            "previous_priority": history.previous_priority,
            "new_priority": history.new_priority,
            "reason": history.reason,
            "changed_by": history.changed_by,
            "changed_by_name": changed_by_name,
            "created_at": history.created_at,
        }
        for history, changed_by_name in rows
    ]
