from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.service import scoped_farms_query
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.models import ActionPlan, Farm, TechnicalVisit
from poultry_fieldops.work_management.service import (
    create_action_plan_record,
    create_target_notification,
    schedule_technical_visit,
)

router = APIRouter(prefix="/work", tags=["work-management"])


class VisitCreate(BaseModel):
    farm_id: uuid.UUID
    technician_id: uuid.UUID
    scheduled_for: datetime
    notes: str | None = Field(default=None, max_length=5000)


class VisitStatusUpdate(BaseModel):
    status: Literal["SCHEDULED", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
    reason: str = Field(min_length=3, max_length=1000)
    notes: str | None = Field(default=None, max_length=5000)


class ActionPlanCreate(BaseModel):
    occurrence_id: uuid.UUID | None = None
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=3, max_length=5000)
    responsible_id: uuid.UUID
    due_at: datetime | None = None


class ActionPlanStatusUpdate(BaseModel):
    status: Literal["OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
    reason: str = Field(min_length=3, max_length=1000)


@router.get("/visits")
async def list_visits(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    query = select(TechnicalVisit).where(
        TechnicalVisit.organization_id == context.organization_id,
        TechnicalVisit.farm_id.in_(farm_ids),
    )
    if context.has_any_role("TECHNICIAN") and not context.has_any_role("ADMIN", "MANAGER"):
        query = query.where(TechnicalVisit.technician_id == context.user_id)
    rows = list(
        (
            await session.scalars(query.order_by(TechnicalVisit.scheduled_for.desc()).limit(200))
        ).all()
    )
    return [
        {
            "id": row.id,
            "farm_id": row.farm_id,
            "technician_id": row.technician_id,
            "scheduled_for": row.scheduled_for,
            "status": row.status,
            "notes": row.notes,
            "created_by": row.created_by,
        }
        for row in rows
    ]


@router.post("/visits", status_code=status.HTTP_201_CREATED)
async def create_visit(
    payload: VisitCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    if context.has_any_role("TECHNICIAN") and not context.has_any_role("ADMIN", "MANAGER"):
        if payload.technician_id != context.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Técnico só pode agendar visita para si.",
            )
    visit = await schedule_technical_visit(
        session,
        context=context,
        farm_id=payload.farm_id,
        technician_id=payload.technician_id,
        scheduled_for=payload.scheduled_for,
        notes=payload.notes,
    )
    await create_target_notification(
        session,
        context=context,
        target_user_id=visit.technician_id,
        notification_type="VISIT_SCHEDULED",
        category="visitas",
        title="Visita técnica agendada",
        description=f"Visita programada para {visit.scheduled_for.isoformat()}.",
        action_url="/work/visits",
        deduplication_key=f"visit:{visit.id}",
        correlation_id=request.state.correlation_id,
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="technical_visit.created",
        entity_type="technical_visit",
        entity_id=visit.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "farm_id": str(visit.farm_id),
            "technician_id": str(visit.technician_id),
            "scheduled_for": visit.scheduled_for.isoformat(),
        },
    )
    await session.commit()
    return {"id": visit.id, "status": visit.status, "scheduled_for": visit.scheduled_for}


@router.patch("/visits/{visit_id}/status")
async def update_visit_status(
    visit_id: uuid.UUID,
    payload: VisitStatusUpdate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    visit = await session.scalar(
        select(TechnicalVisit).where(
            TechnicalVisit.id == visit_id,
            TechnicalVisit.organization_id == context.organization_id,
        )
    )
    if visit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita não encontrada.")
    farm_ids = set(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    if visit.farm_id not in farm_ids:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visita não encontrada.")
    if context.has_any_role("TECHNICIAN") and not context.has_any_role("ADMIN", "MANAGER"):
        if visit.technician_id != context.user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado.")
    previous = visit.status
    visit.status = payload.status
    if payload.notes is not None:
        visit.notes = payload.notes
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="technical_visit.status_changed",
        entity_type="technical_visit",
        entity_id=visit.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": previous},
        after={"status": visit.status},
        reason=payload.reason,
    )
    await session.commit()
    return {"id": visit.id, "status": visit.status}


@router.get("/action-plans")
async def list_action_plans(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    query = select(ActionPlan).where(ActionPlan.organization_id == context.organization_id)
    if not context.has_any_role("ADMIN", "MANAGER"):
        query = query.where(ActionPlan.responsible_id == context.user_id)
    rows = list(
        (await session.scalars(query.order_by(ActionPlan.created_at.desc()).limit(200))).all()
    )
    return [
        {
            "id": row.id,
            "occurrence_id": row.occurrence_id,
            "title": row.title,
            "description": row.description,
            "responsible_id": row.responsible_id,
            "due_at": row.due_at,
            "status": row.status,
            "created_by": row.created_by,
        }
        for row in rows
    ]


@router.post("/action-plans", status_code=status.HTTP_201_CREATED)
async def create_action_plan(
    payload: ActionPlanCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    plan = await create_action_plan_record(
        session,
        context=context,
        title=payload.title,
        description=payload.description,
        responsible_id=payload.responsible_id,
        due_at=payload.due_at,
        occurrence_id=payload.occurrence_id,
    )
    await create_target_notification(
        session,
        context=context,
        target_user_id=plan.responsible_id,
        notification_type="ACTION_PLAN_CREATED",
        category="tarefas",
        title=plan.title,
        description=plan.description,
        action_url="/work/action-plans",
        deduplication_key=f"action-plan:{plan.id}",
        correlation_id=request.state.correlation_id,
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="action_plan.created",
        entity_type="action_plan",
        entity_id=plan.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={
            "title": plan.title,
            "responsible_id": str(plan.responsible_id),
            "occurrence_id": str(plan.occurrence_id) if plan.occurrence_id else None,
        },
    )
    await session.commit()
    return {"id": plan.id, "status": plan.status, "responsible_id": plan.responsible_id}


@router.patch("/action-plans/{plan_id}/status")
async def update_action_plan_status(
    plan_id: uuid.UUID,
    payload: ActionPlanStatusUpdate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    plan = await session.scalar(
        select(ActionPlan).where(
            ActionPlan.id == plan_id,
            ActionPlan.organization_id == context.organization_id,
        )
    )
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plano não encontrado.")
    if not context.has_any_role("ADMIN", "MANAGER"):
        if plan.responsible_id != context.user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado.")
    previous = plan.status
    plan.status = payload.status
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="action_plan.status_changed",
        entity_type="action_plan",
        entity_id=plan.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": previous},
        after={"status": plan.status},
        reason=payload.reason,
    )
    await session.commit()
    return {"id": plan.id, "status": plan.status}
