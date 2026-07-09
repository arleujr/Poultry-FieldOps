from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import require_roles
from poultry_fieldops.models import (
    AuditLog,
    Farm,
    Role,
    Team,
    User,
    UserFarmAssignment,
    UserRole,
)
from poultry_fieldops.security import hash_password

router = APIRouter(prefix="/admin", tags=["administration"])


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=12, max_length=128)
    team_id: uuid.UUID | None = None
    role_codes: list[str] = Field(min_length=1)
    locale: str = Field(default="pt-BR", max_length=10)
    timezone: str = Field(default="America/Sao_Paulo", max_length=64)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    team_id: uuid.UUID | None = None
    active: bool | None = None
    locale: str | None = Field(default=None, max_length=10)
    timezone: str | None = Field(default=None, max_length=64)


class UserRolesUpdate(BaseModel):
    role_codes: list[str] = Field(min_length=1)


class FarmAssignmentCreate(BaseModel):
    user_id: uuid.UUID
    farm_id: uuid.UUID
    scope: Literal["READ", "READ_WRITE"] = "READ_WRITE"


async def _team_in_organization(
    session: AsyncSession,
    organization_id: uuid.UUID,
    team_id: uuid.UUID | None,
) -> Team | None:
    if team_id is None:
        return None
    team = await session.scalar(
        select(Team).where(
            Team.id == team_id,
            Team.organization_id == organization_id,
            Team.active.is_(True),
        )
    )
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Equipe não encontrada.")
    return team


async def _user_in_organization(
    session: AsyncSession,
    context: AuthContext,
    user_id: uuid.UUID,
) -> User:
    user = await session.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == context.organization_id,
        )
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")
    return user


async def _roles_by_codes(session: AsyncSession, role_codes: list[str]) -> list[Role]:
    unique_codes = sorted(set(role_codes))
    roles = list((await session.scalars(select(Role).where(Role.code.in_(unique_codes)))).all())
    if {role.code for role in roles} != set(unique_codes):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Papel inválido."
        )
    return roles


@router.get("/teams")
async def list_teams(
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    teams = list(
        (
            await session.scalars(
                select(Team)
                .where(Team.organization_id == context.organization_id)
                .order_by(Team.name)
            )
        ).all()
    )
    return [{"id": team.id, "name": team.name, "active": team.active} for team in teams]


@router.post("/teams", status_code=status.HTTP_201_CREATED)
async def create_team(
    payload: TeamCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    team = Team(organization_id=context.organization_id, name=payload.name.strip())
    session.add(team)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma equipe com esse nome.",
        ) from exc
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="team.created",
        entity_type="team",
        entity_id=team.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"name": team.name},
    )
    await session.commit()
    return {"id": team.id, "name": team.name, "active": team.active}


@router.get("/roles")
async def list_roles(
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    roles = list((await session.scalars(select(Role).order_by(Role.code))).all())
    return [
        {"id": role.id, "code": role.code, "name": role.name, "permissions": role.permissions}
        for role in roles
    ]


@router.get("/users")
async def list_users(
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    users = list(
        (
            await session.scalars(
                select(User)
                .where(User.organization_id == context.organization_id)
                .order_by(User.full_name)
            )
        ).all()
    )
    role_rows = (
        await session.execute(
            select(UserRole.user_id, Role.code)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.organization_id == context.organization_id)
        )
    ).all()
    roles_by_user: dict[uuid.UUID, list[str]] = {}
    for user_id, role_code in role_rows:
        roles_by_user.setdefault(user_id, []).append(role_code)
    return [
        {
            "id": user.id,
            "team_id": user.team_id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "active": user.active,
            "locale": user.locale,
            "timezone": user.timezone,
            "roles": sorted(roles_by_user.get(user.id, [])),
        }
        for user in users
    ]


@router.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    await _team_in_organization(session, context.organization_id, payload.team_id)
    roles = await _roles_by_codes(session, payload.role_codes)
    user = User(
        organization_id=context.organization_id,
        team_id=payload.team_id,
        full_name=payload.full_name.strip(),
        email=str(payload.email).lower(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        locale=payload.locale,
        timezone=payload.timezone,
    )
    session.add(user)
    try:
        await session.flush()
        for role in roles:
            session.add(
                UserRole(
                    organization_id=context.organization_id,
                    user_id=user.id,
                    role_id=role.id,
                )
            )
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="E-mail ou papel já cadastrado.",
        ) from exc
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"email": user.email, "roles": sorted(role.code for role in roles)},
    )
    await session.commit()
    return {"id": user.id, "email": user.email, "roles": sorted(role.code for role in roles)}


@router.patch("/users/{user_id}")
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    user = await _user_in_organization(session, context, user_id)
    if payload.team_id is not None:
        await _team_in_organization(session, context.organization_id, payload.team_id)
    before: dict[str, object] = {
        "full_name": user.full_name,
        "phone": user.phone,
        "team_id": str(user.team_id) if user.team_id else None,
        "active": user.active,
        "locale": user.locale,
        "timezone": user.timezone,
    }
    values = payload.model_dump(exclude_unset=True)
    for field, value in values.items():
        setattr(user, field, value)
    if "active" in values and payload.active is False:
        user.token_version += 1
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="user.updated",
        entity_type="user",
        entity_id=user.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before=before,
        after=values,
    )
    await session.commit()
    return {"id": user.id, "active": user.active, "team_id": user.team_id}


@router.put("/users/{user_id}/roles")
async def replace_user_roles(
    user_id: uuid.UUID,
    payload: UserRolesUpdate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    user = await _user_in_organization(session, context, user_id)
    roles = await _roles_by_codes(session, payload.role_codes)
    previous_codes = list(
        (
            await session.scalars(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(
                    UserRole.organization_id == context.organization_id,
                    UserRole.user_id == user.id,
                )
            )
        ).all()
    )
    await session.execute(
        delete(UserRole).where(
            UserRole.organization_id == context.organization_id,
            UserRole.user_id == user.id,
        )
    )
    for role in roles:
        session.add(
            UserRole(
                organization_id=context.organization_id,
                user_id=user.id,
                role_id=role.id,
            )
        )
    user.token_version += 1
    new_codes = sorted(role.code for role in roles)
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="user.roles_replaced",
        entity_type="user",
        entity_id=user.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"roles": sorted(previous_codes)},
        after={"roles": new_codes},
    )
    await session.commit()
    return {"id": user.id, "roles": new_codes}


@router.post("/farm-assignments", status_code=status.HTTP_201_CREATED)
async def create_farm_assignment(
    payload: FarmAssignmentCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    user = await _user_in_organization(session, context, payload.user_id)
    farm = await session.scalar(
        select(Farm).where(
            Farm.id == payload.farm_id,
            Farm.organization_id == context.organization_id,
        )
    )
    if farm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Granja não encontrada.")
    assignment = await session.scalar(
        select(UserFarmAssignment).where(
            UserFarmAssignment.organization_id == context.organization_id,
            UserFarmAssignment.user_id == user.id,
            UserFarmAssignment.farm_id == farm.id,
        )
    )
    created = assignment is None
    if assignment is None:
        assignment = UserFarmAssignment(
            organization_id=context.organization_id,
            user_id=user.id,
            farm_id=farm.id,
            scope=payload.scope,
        )
        session.add(assignment)
        await session.flush()
    else:
        assignment.scope = payload.scope
    user.token_version += 1
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="farm_assignment.created" if created else "farm_assignment.updated",
        entity_type="user_farm_assignment",
        entity_id=assignment.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"user_id": str(user.id), "farm_id": str(farm.id), "scope": assignment.scope},
    )
    await session.commit()
    return {"id": assignment.id, "created": created, "scope": assignment.scope}


@router.delete(
    "/farm-assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_farm_assignment(
    assignment_id: uuid.UUID,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> Response:
    assignment = await session.scalar(
        select(UserFarmAssignment).where(
            UserFarmAssignment.id == assignment_id,
            UserFarmAssignment.organization_id == context.organization_id,
        )
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Atribuição não encontrada."
        )
    user = await _user_in_organization(session, context, assignment.user_id)
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="farm_assignment.deleted",
        entity_type="user_farm_assignment",
        entity_id=assignment.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={
            "user_id": str(assignment.user_id),
            "farm_id": str(assignment.farm_id),
            "scope": assignment.scope,
        },
    )
    await session.delete(assignment)
    user.token_version += 1
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/audit")
async def list_audit_logs(
    limit: int = 100,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    safe_limit = min(max(limit, 1), 500)
    rows = list(
        (
            await session.scalars(
                select(AuditLog)
                .where(AuditLog.organization_id == context.organization_id)
                .order_by(AuditLog.created_at.desc())
                .limit(safe_limit)
            )
        ).all()
    )
    return [
        {
            "id": row.id,
            "actor_user_id": row.actor_user_id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "before": row.before,
            "after": row.after,
            "reason": row.reason,
            "source": row.source,
            "correlation_id": row.correlation_id,
            "created_at": row.created_at,
        }
        for row in rows
    ]
