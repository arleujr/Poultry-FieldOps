from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.feed.schemas import FeedTypeCreate
from poultry_fieldops.models import FeedType

router = APIRouter(prefix="/feed", tags=["feed-types"])


@router.get("/types")
async def list_feed_types(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    rows = list(
        (
            await session.scalars(
                select(FeedType)
                .where(
                    FeedType.organization_id == context.organization_id,
                    FeedType.active.is_(True),
                )
                .order_by(FeedType.name)
            )
        ).all()
    )
    return [{"id": row.id, "name": row.name, "code": row.code, "unit": row.unit} for row in rows]


@router.post("/types", status_code=status.HTTP_201_CREATED)
async def create_feed_type(
    payload: FeedTypeCreate,
    context: AuthContext = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    item = FeedType(
        organization_id=context.organization_id,
        name=payload.name.strip(),
        code=payload.code,
        created_by=context.user_id,
    )
    session.add(item)
    await session.commit()
    return {"id": item.id, "name": item.name, "code": item.code}
