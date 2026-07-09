import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context
from poultry_fieldops.models import Notification

router = APIRouter(prefix="/events", tags=["events"])


@router.get("/stream")
async def stream_events(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    async def event_generator() -> AsyncIterator[str]:
        last_count: int | None = None
        while True:
            count = int(
                await session.scalar(
                    select(func.count(Notification.id)).where(
                        Notification.organization_id == context.organization_id,
                        Notification.target_user_id == context.user_id,
                        Notification.read_at.is_(None),
                    )
                )
                or 0
            )
            if count != last_count:
                yield f"event: notifications\ndata: {json.dumps({'unread': count})}\n\n"
                last_count = count
            else:
                yield ": keep-alive\n\n"
            await asyncio.sleep(10)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
