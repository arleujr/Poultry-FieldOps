import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_flock_scope
from poultry_fieldops.context import AuthContext
from poultry_fieldops.daily_records.schemas import (
    DailyRecordCorrection,
    DailyRecordCreate,
    DailyRecordRead,
)
from poultry_fieldops.daily_records.service import correct_daily_record, create_daily_record
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.models import DailyRecord

router = APIRouter(prefix="/daily-records", tags=["daily-records"])


@router.post("", response_model=DailyRecordRead, status_code=status.HTTP_201_CREATED)
async def create_record(
    payload: DailyRecordCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> DailyRecord:
    return await create_daily_record(
        session,
        payload=payload,
        context=context,
        correlation_id=request.state.correlation_id,
    )


@router.get("", response_model=list[DailyRecordRead])
async def list_records(
    flock_id: uuid.UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[DailyRecord]:
    await resolve_flock_scope(session, context, flock_id)
    query = select(DailyRecord).where(
        DailyRecord.organization_id == context.organization_id,
        DailyRecord.flock_id == flock_id,
    )
    if start_date is not None:
        query = query.where(DailyRecord.record_date >= start_date)
    if end_date is not None:
        query = query.where(DailyRecord.record_date <= end_date)
    return list((await session.scalars(query.order_by(DailyRecord.record_date.desc()))).all())


@router.get("/{record_id}", response_model=DailyRecordRead)
async def get_record(
    record_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> DailyRecord:
    record = await session.scalar(
        select(DailyRecord).where(
            DailyRecord.id == record_id,
            DailyRecord.organization_id == context.organization_id,
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Registro não encontrado."
        )
    await resolve_flock_scope(session, context, record.flock_id)
    return record


@router.patch("/{record_id}/corrections", response_model=DailyRecordRead)
async def correct_record(
    record_id: uuid.UUID,
    payload: DailyRecordCorrection,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> DailyRecord:
    record = await session.scalar(
        select(DailyRecord).where(
            DailyRecord.id == record_id,
            DailyRecord.organization_id == context.organization_id,
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Registro não encontrado."
        )
    await resolve_flock_scope(session, context, record.flock_id)
    return await correct_daily_record(
        session,
        record=record,
        payload=payload,
        context=context,
        correlation_id=request.state.correlation_id,
    )
