from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.agenda.schemas import ActivityUpdate
from poultry_fieldops.agenda.service import (
    activity_history_payload,
    agenda_payload,
    resolve_activity,
)
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context
from poultry_fieldops.models import ScheduledActivityHistory, User, UserFarmAssignment

router = APIRouter(prefix="/agenda", tags=["agenda"])

_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"PENDING", "IN_PROGRESS", "COMPLETED", "CANCELLED"},
    "IN_PROGRESS": {"PENDING", "IN_PROGRESS", "COMPLETED", "CANCELLED"},
    "CANCELLED": {"PENDING", "CANCELLED"},
    "COMPLETED": {"PENDING", "COMPLETED"},
}


@router.get("")
async def list_agenda(
    start_date: date | None = None,
    end_date: date | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    activity_type: str | None = None,
    farm_id: uuid.UUID | None = None,
    assigned_to: uuid.UUID | None = None,
    include_completed: bool = False,
    limit: int = Query(default=200, ge=1, le=500),
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    user = await session.scalar(
        select(User).where(
            User.id == context.user_id, User.organization_id == context.organization_id
        )
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário inválido.")
    try:
        user_zone = ZoneInfo(user.timezone)
    except ZoneInfoNotFoundError:
        user_zone = ZoneInfo("UTC")
    today = datetime.now(UTC).astimezone(user_zone).date()
    period_start = start_date or (today - timedelta(days=7))
    period_end = end_date or (today + timedelta(days=14))
    if period_end < period_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A data final deve ser igual ou posterior à data inicial.",
        )
    if (period_end - period_start).days > 120:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O período máximo da agenda é de 120 dias.",
        )
    return await agenda_payload(
        session,
        context=context,
        start_date=period_start,
        end_date=period_end,
        timezone_name=user.timezone,
        status_filter=status_filter,
        activity_type=activity_type,
        farm_id=farm_id,
        assigned_to=assigned_to,
        include_completed=include_completed,
        limit=limit,
    )


@router.patch("/activities/{activity_id}")
async def update_activity(
    activity_id: uuid.UUID,
    payload: ActivityUpdate,
    request: Request,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    activity = await resolve_activity(session, context=context, activity_id=activity_id)
    is_manager = context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN")
    if context.has_any_role("FARM_WORKER") and not is_manager:
        if activity.assigned_to not in {None, context.user_id}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado.")
        if (
            payload.due_at is not None
            or payload.priority is not None
            or payload.assigned_to is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="O granjeiro não pode reprogramar ou reatribuir esta atividade.",
            )
        if payload.status not in {"IN_PROGRESS", "COMPLETED"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Transição não permitida para este perfil.",
            )

    previous_status = activity.status
    previous_due_at = activity.due_at
    previous_priority = activity.priority
    new_status = payload.status or activity.status
    changes_execution_state = (
        new_status in {"IN_PROGRESS", "COMPLETED"} and new_status != activity.status
    )
    is_executor = (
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
    if changes_execution_state and not is_executor:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Somente o responsável pela atividade pode iniciá-la ou concluí-la.",
        )
    if new_status not in _ALLOWED_TRANSITIONS.get(activity.status, set()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Não é possível alterar a atividade de {activity.status} para {new_status}.",
        )
    if (
        activity.status == "COMPLETED"
        and new_status == "PENDING"
        and not context.has_any_role("ADMIN", "MANAGER")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Somente gerente ou administrador pode reabrir uma atividade concluída.",
        )

    activity.status = new_status
    if payload.due_at is not None:
        if activity.status == "COMPLETED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Atividade concluída não pode ser reprogramada.",
            )
        activity.due_at = payload.due_at
    if payload.priority is not None:
        activity.priority = payload.priority
    if payload.assigned_to is not None:
        assigned_user = await session.scalar(
            select(User).where(
                User.id == payload.assigned_to,
                User.organization_id == context.organization_id,
                User.active.is_(True),
            )
        )
        if assigned_user is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Responsável inválido.",
            )
        if context.has_any_role("MANAGER") and not context.has_any_role("ADMIN"):
            if context.team_id is None or assigned_user.team_id != context.team_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Responsável fora da equipe gerenciada.",
                )
        if context.has_any_role("TECHNICIAN") and not context.has_any_role("ADMIN", "MANAGER"):
            assignment_exists = assigned_user.id == context.user_id or await session.scalar(
                select(UserFarmAssignment.id).where(
                    UserFarmAssignment.organization_id == context.organization_id,
                    UserFarmAssignment.user_id == assigned_user.id,
                    UserFarmAssignment.farm_id == activity.farm_id,
                )
            )
            if not assignment_exists:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Responsável sem vínculo com a granja da atividade.",
                )
        activity.assigned_to = assigned_user.id

    now = datetime.now(UTC)
    if activity.status == "COMPLETED":
        activity.completed_at = now
        activity.completion_notes = payload.completion_notes
    elif previous_status == "COMPLETED" and activity.status == "PENDING":
        activity.completed_at = None
        activity.completion_notes = None

    history = ScheduledActivityHistory(
        organization_id=context.organization_id,
        activity_id=activity.id,
        previous_status=previous_status,
        new_status=activity.status,
        previous_due_at=previous_due_at,
        new_due_at=activity.due_at,
        previous_priority=previous_priority,
        new_priority=activity.priority,
        reason=payload.reason,
        changed_by=context.user_id,
    )
    session.add(history)
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="scheduled_activity.updated",
        entity_type="scheduled_activity",
        entity_id=activity.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={
            "status": previous_status,
            "due_at": previous_due_at.isoformat(),
            "priority": previous_priority,
        },
        after={
            "status": activity.status,
            "due_at": activity.due_at.isoformat(),
            "priority": activity.priority,
            "assigned_to": str(activity.assigned_to) if activity.assigned_to else None,
        },
        reason=payload.reason,
    )
    await session.commit()
    return {
        "id": activity.id,
        "status": activity.status,
        "due_at": activity.due_at,
        "priority": activity.priority,
        "assigned_to": activity.assigned_to,
        "completed_at": activity.completed_at,
    }


@router.get("/activities/{activity_id}/history")
async def activity_history(
    activity_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    activity = await resolve_activity(session, context=context, activity_id=activity_id)
    return await activity_history_payload(session, activity=activity)
