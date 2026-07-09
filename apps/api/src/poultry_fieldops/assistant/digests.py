"""Create and schedule operational digests through the transactional outbox."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.services import OperationalDigestService
from poultry_fieldops.config import Settings
from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import Notification, OutboxEvent, User
from poultry_fieldops.outbox.service import enqueue_event
from poultry_fieldops.user_context import build_user_context

DigestType = Literal["MORNING", "MIDDAY", "EVENING", "WEEKLY"]

digest_service = OperationalDigestService()


async def create_digest_notification(
    session: AsyncSession,
    *,
    context: AuthContext,
    digest_type: DigestType,
    target_date: date,
    correlation_id: str,
) -> tuple[Notification | None, dict[str, object] | None, str]:
    deduplication_key = f"digest:{context.user_id}:{digest_type}:{target_date.isoformat()}"
    existing = await session.scalar(
        select(Notification).where(
            Notification.organization_id == context.organization_id,
            Notification.target_user_id == context.user_id,
            Notification.deduplication_key == deduplication_key,
        )
    )
    if existing is not None:
        return existing, {"text": existing.description}, "already_created"

    digest = await digest_service.generate(
        session,
        context=context,
        digest_type=digest_type,
        target_date=target_date,
    )
    if digest is None:
        return None, None, "empty_digest"

    text = str(digest.content.get("text", ""))
    notification = Notification(
        organization_id=context.organization_id,
        team_id=context.team_id,
        target_user_id=context.user_id,
        type="OPERATIONAL_DIGEST",
        category="registros pendentes",
        title=f"Resumo operacional — {digest_type.lower()}",
        description=text,
        severity="INFO",
        channels=["IN_APP", "DIGEST"],
        action_url="/assistant",
        metadata_json={"digest_id": str(digest.id), "digest_type": digest_type},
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
    return notification, digest.content, "created"


def due_digest_types(local_now: datetime, settings: Settings) -> list[DigestType]:
    due: list[DigestType] = []
    if local_now.hour == settings.digest_morning_hour:
        due.append("MORNING")
        if local_now.weekday() == settings.digest_weekly_weekday:
            due.append("WEEKLY")
    if local_now.hour == settings.digest_midday_hour:
        due.append("MIDDAY")
    if local_now.hour == settings.digest_evening_hour:
        due.append("EVENING")
    return due


async def schedule_due_digest_events(
    session: AsyncSession,
    *,
    settings: Settings,
    now: datetime | None = None,
) -> int:
    if not settings.digest_scheduler_enabled:
        return 0
    current = now or datetime.now(UTC)
    users = list((await session.scalars(select(User).where(User.active.is_(True)))).all())
    created = 0
    for user in users:
        try:
            local_now = current.astimezone(ZoneInfo(user.timezone or settings.local_timezone))
        except Exception:
            local_now = current.astimezone(ZoneInfo(settings.local_timezone))
        for digest_type in due_digest_types(local_now, settings):
            key = f"digest-schedule:{user.id}:{digest_type}:{local_now.date().isoformat()}"
            existing = await session.scalar(
                select(OutboxEvent.id).where(
                    OutboxEvent.organization_id == user.organization_id,
                    OutboxEvent.idempotency_key == key,
                )
            )
            if existing is not None:
                continue
            event = OutboxEvent(
                organization_id=user.organization_id,
                event_type="operational_digest.generate",
                aggregate_type="user",
                aggregate_id=user.id,
                payload={
                    "user_id": str(user.id),
                    "digest_type": digest_type,
                    "target_date": local_now.date().isoformat(),
                },
                correlation_id=str(uuid.uuid4()),
                idempotency_key=key,
            )
            session.add(event)
            created += 1
    if created:
        await session.commit()
    return created


async def process_digest_event(session: AsyncSession, event: OutboxEvent) -> None:
    user = await session.get(User, uuid.UUID(str(event.payload["user_id"])))
    if user is None or not user.active or user.organization_id != event.organization_id:
        return
    context = await build_user_context(session, user)
    digest_type = str(event.payload["digest_type"])
    if digest_type not in {"MORNING", "MIDDAY", "EVENING", "WEEKLY"}:
        return
    await create_digest_notification(
        session,
        context=context,
        digest_type=digest_type,  # type: ignore[arg-type]
        target_date=date.fromisoformat(str(event.payload["target_date"])),
        correlation_id=event.correlation_id,
    )
    await session.commit()
