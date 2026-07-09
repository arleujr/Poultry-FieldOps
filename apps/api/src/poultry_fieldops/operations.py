import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.models import Farm, Flock, PoultryHouse, Team

router = APIRouter(prefix="/operations", tags=["operations"])


class FarmCreate(BaseModel):
    team_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=2)


class HouseCreate(BaseModel):
    farm_id: uuid.UUID
    name: str = Field(min_length=2, max_length=120)
    capacity: int | None = Field(default=None, gt=0)


class FlockCreate(BaseModel):
    poultry_house_id: uuid.UUID
    code: str = Field(min_length=2, max_length=80)
    placed_at: date
    initial_bird_count: int = Field(gt=0)


async def _farm_query(context: AuthContext) -> Select[tuple[Farm]]:
    query = select(Farm).where(
        Farm.organization_id == context.organization_id, Farm.active.is_(True)
    )
    if context.has_any_role("ADMIN"):
        return query
    if context.has_any_role("MANAGER"):
        if context.team_id is not None:
            query = query.where(Farm.team_id == context.team_id)
        return query
    return query.where(Farm.id.in_(context.farm_ids))


@router.get("/farms")
async def list_farms(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    farms = (await session.scalars(await _farm_query(context))).all()
    return [
        {
            "id": farm.id,
            "team_id": farm.team_id,
            "name": farm.name,
            "city": farm.city,
            "state": farm.state,
        }
        for farm in farms
    ]


@router.post("/farms", status_code=status.HTTP_201_CREATED)
async def create_farm(
    payload: FarmCreate,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    team = await session.scalar(
        select(Team).where(
            Team.id == payload.team_id, Team.organization_id == context.organization_id
        )
    )
    if team is None or (context.has_any_role("MANAGER") and team.id != context.team_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Equipe não encontrada.")
    farm = Farm(
        organization_id=context.organization_id,
        team_id=team.id,
        name=payload.name,
        city=payload.city,
        state=payload.state,
        created_by=context.user_id,
    )
    session.add(farm)
    await session.commit()
    return {"id": farm.id, "name": farm.name}


@router.get("/houses")
async def list_houses(
    farm_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    farm = await session.scalar((await _farm_query(context)).where(Farm.id == farm_id))
    if farm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Granja não encontrada.")
    houses = (
        await session.scalars(
            select(PoultryHouse).where(
                PoultryHouse.organization_id == context.organization_id,
                PoultryHouse.farm_id == farm_id,
                PoultryHouse.active.is_(True),
            )
        )
    ).all()
    return [
        {"id": house.id, "farm_id": house.farm_id, "name": house.name, "capacity": house.capacity}
        for house in houses
    ]


@router.post("/houses", status_code=status.HTTP_201_CREATED)
async def create_house(
    payload: HouseCreate,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    farm = await session.scalar((await _farm_query(context)).where(Farm.id == payload.farm_id))
    if farm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Granja não encontrada.")
    house = PoultryHouse(
        organization_id=context.organization_id,
        farm_id=farm.id,
        name=payload.name,
        capacity=payload.capacity,
        created_by=context.user_id,
    )
    session.add(house)
    await session.commit()
    return {"id": house.id, "name": house.name}


@router.get("/flocks")
async def list_flocks(
    farm_id: uuid.UUID | None = None,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    query = (
        select(Flock, PoultryHouse, Farm)
        .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
        .join(Farm, Farm.id == PoultryHouse.farm_id)
        .where(Flock.organization_id == context.organization_id, Flock.status == "ACTIVE")
    )
    if farm_id is not None:
        query = query.where(Farm.id == farm_id)
    if not context.has_any_role("ADMIN"):
        if context.has_any_role("MANAGER") and context.team_id is not None:
            query = query.where(Farm.team_id == context.team_id)
        else:
            query = query.where(Farm.id.in_(context.farm_ids))
    rows = (await session.execute(query)).all()
    return [
        {
            "id": flock.id,
            "code": flock.code,
            "placed_at": flock.placed_at,
            "initial_bird_count": flock.initial_bird_count,
            "poultry_house_id": house.id,
            "poultry_house_name": house.name,
            "farm_id": farm.id,
            "farm_name": farm.name,
        }
        for flock, house, farm in rows
    ]


@router.post("/flocks", status_code=status.HTTP_201_CREATED)
async def create_flock(
    payload: FlockCreate,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    row = (
        await session.execute(
            select(PoultryHouse, Farm)
            .join(Farm, Farm.id == PoultryHouse.farm_id)
            .where(
                PoultryHouse.id == payload.poultry_house_id,
                PoultryHouse.organization_id == context.organization_id,
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aviário não encontrado.")
    house, farm = row
    if context.has_any_role("MANAGER") and context.team_id != farm.team_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Acesso ao aviário negado."
        )
    if not context.has_any_role("ADMIN", "MANAGER") and farm.id not in context.farm_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Acesso ao aviário negado."
        )
    flock = Flock(
        organization_id=context.organization_id,
        poultry_house_id=house.id,
        code=payload.code,
        placed_at=payload.placed_at,
        initial_bird_count=payload.initial_bird_count,
        created_by=context.user_id,
    )
    session.add(flock)
    await session.commit()
    return {"id": flock.id, "code": flock.code}
