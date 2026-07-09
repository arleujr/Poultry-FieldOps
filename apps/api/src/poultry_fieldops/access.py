import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import Farm, Flock, PoultryHouse


async def resolve_flock_scope(
    session: AsyncSession,
    context: AuthContext,
    flock_id: uuid.UUID,
) -> tuple[Flock, PoultryHouse, Farm]:
    row = (
        await session.execute(
            select(Flock, PoultryHouse, Farm)
            .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
            .join(Farm, Farm.id == PoultryHouse.farm_id)
            .where(Flock.id == flock_id, Flock.organization_id == context.organization_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lote não encontrado.")
    flock, house, farm = row
    allowed = False
    if context.has_any_role("ADMIN"):
        allowed = True
    elif context.has_any_role("MANAGER"):
        allowed = context.team_id is not None and farm.team_id == context.team_id
    else:
        allowed = farm.id in context.farm_ids
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso ao lote negado.")
    return flock, house, farm


async def resolve_farm_scope(
    session: AsyncSession,
    context: AuthContext,
    farm_id: uuid.UUID,
) -> Farm:
    farm = await session.scalar(
        select(Farm).where(Farm.id == farm_id, Farm.organization_id == context.organization_id)
    )
    if farm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Granja não encontrada.")
    if context.has_any_role("ADMIN"):
        return farm
    if context.has_any_role("MANAGER") and context.team_id == farm.team_id:
        return farm
    if farm.id in context.farm_ids:
        return farm
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso à granja negado.")
