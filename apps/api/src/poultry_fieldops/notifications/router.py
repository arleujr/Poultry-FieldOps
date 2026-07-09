import hashlib
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.config import get_settings
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context
from poultry_fieldops.models import Notification, PushSubscription
from poultry_fieldops.notifications.service import mark_notification_read

router = APIRouter(prefix="/notifications", tags=["notifications"])


class PushSubscriptionCreate(BaseModel):
    endpoint: str = Field(min_length=10)
    keys: dict[str, str]


class PushConfiguration(BaseModel):
    enabled: bool
    public_key: str | None


@router.get("/push-configuration", response_model=PushConfiguration)
async def push_configuration(
    context: AuthContext = Depends(get_auth_context),
) -> PushConfiguration:
    del context
    settings = get_settings()
    enabled = settings.push_provider.lower() == "webpush" and bool(
        settings.vapid_private_key and settings.vapid_public_key
    )
    return PushConfiguration(
        enabled=enabled,
        public_key=settings.vapid_public_key if enabled else None,
    )


@router.get("")
async def list_notifications(
    unread_only: bool = False,
    category: str | None = None,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    query = select(Notification).where(
        Notification.organization_id == context.organization_id,
        Notification.target_user_id == context.user_id,
    )
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    if category:
        query = query.where(Notification.category == category)
    rows = list(
        (await session.scalars(query.order_by(Notification.created_at.desc()).limit(100))).all()
    )
    return [
        {
            "id": item.id,
            "type": item.type,
            "category": item.category,
            "title": item.title,
            "description": item.description,
            "severity": item.severity,
            "read_at": item.read_at,
            "acknowledged_at": item.acknowledged_at,
            "resolved_at": item.resolved_at,
            "action_url": item.action_url,
            "created_at": item.created_at,
        }
        for item in rows
    ]


async def _owned_notification(
    session: AsyncSession, context: AuthContext, notification_id: uuid.UUID
) -> Notification:
    notification = await session.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.organization_id == context.organization_id,
            Notification.target_user_id == context.user_id,
        )
    )
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Notificação não encontrada."
        )
    return notification


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def read_notification(
    notification_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> None:
    notification = await _owned_notification(session, context, notification_id)
    await mark_notification_read(session, notification)


@router.post("/{notification_id}/acknowledge", status_code=status.HTTP_204_NO_CONTENT)
async def acknowledge_notification(
    notification_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> None:
    notification = await _owned_notification(session, context, notification_id)
    await mark_notification_read(session, notification, acknowledge=True)


@router.post("/push-subscriptions", status_code=status.HTTP_201_CREATED)
async def subscribe_push(
    payload: PushSubscriptionCreate,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    p256dh = payload.keys.get("p256dh")
    auth = payload.keys.get("auth")
    if not p256dh or not auth:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Chaves inválidas."
        )
    endpoint_hash = hashlib.sha256(payload.endpoint.encode()).hexdigest()
    existing = await session.scalar(
        select(PushSubscription).where(
            PushSubscription.user_id == context.user_id,
            PushSubscription.endpoint_hash == endpoint_hash,
        )
    )
    if existing is None:
        existing = PushSubscription(
            organization_id=context.organization_id,
            user_id=context.user_id,
            endpoint=payload.endpoint,
            endpoint_hash=endpoint_hash,
            p256dh=p256dh,
            auth=auth,
        )
        session.add(existing)
    else:
        existing.endpoint = payload.endpoint
        existing.p256dh = p256dh
        existing.auth = auth
        existing.active = True
        existing.revoked_at = None
    await session.commit()
    return {"id": existing.id, "active": existing.active}


@router.delete("/push-subscriptions/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_push(
    subscription_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> None:
    subscription = await session.scalar(
        select(PushSubscription).where(
            PushSubscription.id == subscription_id,
            PushSubscription.organization_id == context.organization_id,
            PushSubscription.user_id == context.user_id,
        )
    )
    if subscription is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Inscrição não encontrada."
        )
    subscription.active = False
    subscription.revoked_at = datetime.now(UTC)
    await session.commit()
