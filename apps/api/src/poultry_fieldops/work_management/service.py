from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_farm_scope
from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import (
    ActionPlan,
    Notification,
    Occurrence,
    Role,
    TechnicalVisit,
    User,
    UserRole,
)
from poultry_fieldops.outbox.service import enqueue_event


async def require_user_role(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    allowed_roles: set[str],
) -> User:
    user = await session.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == organization_id,
            User.active.is_(True),
        )
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")
    role_codes = set(
        (
            await session.scalars(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(
                    UserRole.organization_id == organization_id,
                    UserRole.user_id == user.id,
                )
            )
        ).all()
    )
    if not role_codes.intersection(allowed_roles):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Usuário não possui papel compatível.",
        )
    return user


async def schedule_technical_visit(
    session: AsyncSession,
    *,
    context: AuthContext,
    farm_id: uuid.UUID,
    technician_id: uuid.UUID,
    scheduled_for: datetime,
    notes: str | None,
) -> TechnicalVisit:
    await resolve_farm_scope(session, context, farm_id)
    await require_user_role(
        session,
        organization_id=context.organization_id,
        user_id=technician_id,
        allowed_roles={"TECHNICIAN"},
    )
    visit = TechnicalVisit(
        organization_id=context.organization_id,
        farm_id=farm_id,
        technician_id=technician_id,
        scheduled_for=scheduled_for,
        notes=notes,
        created_by=context.user_id,
    )
    session.add(visit)
    await session.flush()
    return visit


async def create_action_plan_record(
    session: AsyncSession,
    *,
    context: AuthContext,
    title: str,
    description: str,
    responsible_id: uuid.UUID,
    due_at: datetime | None,
    occurrence_id: uuid.UUID | None,
) -> ActionPlan:
    await require_user_role(
        session,
        organization_id=context.organization_id,
        user_id=responsible_id,
        allowed_roles={"ADMIN", "MANAGER", "TECHNICIAN"},
    )
    if occurrence_id is not None:
        occurrence = await session.scalar(
            select(Occurrence).where(
                Occurrence.id == occurrence_id,
                Occurrence.organization_id == context.organization_id,
            )
        )
        if occurrence is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ocorrência não encontrada.",
            )
        await resolve_farm_scope(session, context, occurrence.farm_id)
    action_plan = ActionPlan(
        organization_id=context.organization_id,
        occurrence_id=occurrence_id,
        title=title,
        description=description,
        responsible_id=responsible_id,
        due_at=due_at,
        created_by=context.user_id,
    )
    session.add(action_plan)
    await session.flush()
    return action_plan


async def create_target_notification(
    session: AsyncSession,
    *,
    context: AuthContext,
    target_user_id: uuid.UUID,
    notification_type: str,
    category: str,
    title: str,
    description: str,
    action_url: str,
    deduplication_key: str,
    correlation_id: str,
) -> Notification:
    existing = await session.scalar(
        select(Notification).where(
            Notification.organization_id == context.organization_id,
            Notification.target_user_id == target_user_id,
            Notification.deduplication_key == deduplication_key,
        )
    )
    if existing is not None:
        return existing
    notification = Notification(
        organization_id=context.organization_id,
        team_id=context.team_id,
        source_user_id=context.user_id,
        target_user_id=target_user_id,
        type=notification_type,
        category=category,
        title=title,
        description=description,
        severity="ATTENTION",
        channels=["IN_APP", "WEB_PUSH"],
        action_url=action_url,
        deduplication_key=deduplication_key,
    )
    session.add(notification)
    await session.flush()
    await enqueue_event(
        session,
        organization_id=context.organization_id,
        event_type="notification.created",
        aggregate_type="notification",
        aggregate_id=notification.id,
        payload={"notification_id": str(notification.id)},
        correlation_id=correlation_id,
        idempotency_key=f"notification-created:{notification.id}",
    )
    return notification
