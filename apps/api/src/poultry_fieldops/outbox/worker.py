from __future__ import annotations

import asyncio
import random
import socket
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.digests import process_digest_event, schedule_due_digest_events
from poultry_fieldops.assistant.services import OccurrenceSummarizationService
from poultry_fieldops.config import get_settings
from poultry_fieldops.database import SessionLocal
from poultry_fieldops.integrations.language_models import build_language_model_provider
from poultry_fieldops.integrations.transcription import build_transcription_provider
from poultry_fieldops.media.storage import build_storage_provider
from poultry_fieldops.models import (
    Alert,
    AlertEvent,
    InboundMessage,
    MediaObject,
    Notification,
    Occurrence,
    OccurrenceMedia,
    OutboxEvent,
    PushSubscription,
    User,
)
from poultry_fieldops.notifications.provider import build_push_provider
from poultry_fieldops.notifications.service import create_alert_notifications
from poultry_fieldops.rules.engine import evaluate_daily_record
from poultry_fieldops.whatsapp.provider import build_whatsapp_provider
from poultry_fieldops.whatsapp.service import process_inbound_message

settings = get_settings()
logger = structlog.get_logger()
worker_id = f"{socket.gethostname()}-{uuid.uuid4()}"
whatsapp_provider = build_whatsapp_provider(settings)
push_provider = build_push_provider(settings)
storage_provider = build_storage_provider(settings)
transcription_provider = build_transcription_provider(settings)
occurrence_summarizer = OccurrenceSummarizationService(build_language_model_provider(settings))
heartbeat_path = Path("/tmp/fieldops-worker-heartbeat")  # noqa: S108


def write_heartbeat() -> None:
    heartbeat_path.touch()


async def claim_event(session: AsyncSession) -> OutboxEvent | None:
    now = datetime.now(UTC)
    event = await session.scalar(
        select(OutboxEvent)
        .where(OutboxEvent.status == "PENDING", OutboxEvent.available_at <= now)
        .order_by(OutboxEvent.created_at)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if event is None:
        return None
    event.status = "PROCESSING"
    event.locked_at = now
    event.locked_by = worker_id
    event.attempts += 1
    await session.commit()
    return event


async def dispatch(session: AsyncSession, event: OutboxEvent) -> None:
    if event.event_type == "whatsapp.inbound":
        message = await session.get(
            InboundMessage, uuid.UUID(str(event.payload["inbound_message_id"]))
        )
        if message is not None:
            await process_inbound_message(session, whatsapp_provider, message, event.correlation_id)
        return
    if event.event_type in {"daily_record.confirmed", "daily_record.corrected"}:
        await evaluate_daily_record(
            session,
            daily_record_id=uuid.UUID(str(event.payload["daily_record_id"])),
            correlation_id=event.correlation_id,
        )
        return
    if event.event_type == "occurrence.opened":
        await process_occurrence_opened(
            session,
            occurrence_id=uuid.UUID(str(event.payload["occurrence_id"])),
            correlation_id=event.correlation_id,
        )
        return
    if event.event_type == "operational_digest.generate":
        await process_digest_event(session, event)
        return
    if event.event_type == "notification.created":
        await deliver_notification(
            session,
            notification_id=uuid.UUID(str(event.payload["notification_id"])),
        )
        return
    if event.event_type == "media.transcription.requested":
        await transcribe_media(
            session,
            media_id=uuid.UUID(str(event.payload["media_id"])),
            occurrence_media_id=uuid.UUID(str(event.payload["occurrence_media_id"])),
        )
        return
    logger.info("outbox_event_ignored", event_type=event.event_type, event_id=str(event.id))


async def process_occurrence_opened(
    session: AsyncSession,
    *,
    occurrence_id: uuid.UUID,
    correlation_id: str,
) -> None:
    occurrence = await session.get(Occurrence, occurrence_id)
    if occurrence is None:
        return
    severity = "ATTENTION"
    deduplication_key = f"occurrence:{occurrence.id}"
    alert = await session.scalar(
        select(Alert).where(
            Alert.organization_id == occurrence.organization_id,
            Alert.deduplication_key == deduplication_key,
        )
    )
    if alert is None:
        alert = Alert(
            organization_id=occurrence.organization_id,
            team_id=occurrence.team_id,
            farm_id=occurrence.farm_id,
            poultry_house_id=occurrence.poultry_house_id,
            flock_id=occurrence.flock_id,
            severity=severity,
            category="OPERATIONAL",
            title="Nova ocorrência de campo",
            description=occurrence.description,
            deduplication_key=deduplication_key,
            requires_acknowledgement=severity == "CRITICAL",
            metadata_json={"occurrence_id": str(occurrence.id)},
        )
        session.add(alert)
        await session.flush()
        session.add(
            AlertEvent(
                organization_id=occurrence.organization_id,
                alert_id=alert.id,
                event_type="CREATED_FROM_OCCURRENCE",
                details={"occurrence_id": str(occurrence.id)},
            )
        )
        await create_alert_notifications(
            session,
            alert=alert,
            target_roles=["TECHNICIAN", "MANAGER"],
            correlation_id=correlation_id,
        )
        await session.commit()


async def deliver_notification(session: AsyncSession, *, notification_id: uuid.UUID) -> None:
    notification = await session.get(Notification, notification_id)
    if notification is None or notification.target_user_id is None:
        return
    user = await session.get(User, notification.target_user_id)
    if user is None:
        return
    delivery = dict(notification.delivery_status)
    if "WEB_PUSH" in notification.channels:
        subscriptions = list(
            (
                await session.scalars(
                    select(PushSubscription).where(
                        PushSubscription.user_id == user.id,
                        PushSubscription.active.is_(True),
                    )
                )
            ).all()
        )
        delivered = 0
        for subscription in subscriptions:
            await push_provider.send(
                {
                    "endpoint": subscription.endpoint,
                    "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
                },
                {
                    "title": notification.title,
                    "body": notification.description,
                    "url": notification.action_url,
                },
            )
            delivered += 1
        delivery["WEB_PUSH"] = {"status": "SENT", "subscriptions": delivered}
    if "WHATSAPP" in notification.channels and user.phone:
        provider_message_id = await whatsapp_provider.send_text_message(
            user.phone,
            f"{notification.title}\n{notification.description}",
        )
        delivery["WHATSAPP"] = {"status": "SENT", "provider_message_id": provider_message_id}
    if "IN_APP" in notification.channels:
        delivery["IN_APP"] = {"status": "AVAILABLE"}
    notification.delivery_status = delivery
    await session.commit()


async def transcribe_media(
    session: AsyncSession,
    *,
    media_id: uuid.UUID,
    occurrence_media_id: uuid.UUID,
) -> None:
    media = await session.get(MediaObject, media_id)
    association = await session.get(OccurrenceMedia, occurrence_media_id)
    if media is None or association is None:
        return
    content = await storage_provider.get(media.storage_key)
    result = await transcription_provider.transcribe(content, media.mime_type)
    if result is not None:
        association.raw_transcription = result.text
        occurrence = await session.get(Occurrence, association.occurrence_id)
        summary = await occurrence_summarizer.summarize(
            result.text,
            category=occurrence.category if occurrence is not None else "other",
            perceived_urgency=(
                occurrence.perceived_urgency if occurrence is not None else "ATTENTION"
            ),
        )
        association.summary = summary.summary
        await session.commit()


async def process_once() -> bool:
    async with SessionLocal() as session:
        event = await claim_event(session)
        if event is None:
            return False
        event_id = event.id
        try:
            await dispatch(session, event)
            event = await session.get(OutboxEvent, event_id)
            if event is not None:
                event.status = "COMPLETED"
                event.locked_at = None
                event.locked_by = None
                await session.commit()
            logger.info("outbox_event_completed", event_id=str(event.id) if event else None)
        except Exception as exc:
            await session.rollback()
            event = await session.get(OutboxEvent, event_id)
            if event is not None:
                event.last_error = f"{type(exc).__name__}: {str(exc)[:800]}"
                event.locked_at = None
                event.locked_by = None
                if event.attempts >= settings.outbox_max_attempts:
                    event.status = "DEAD_LETTER"
                else:
                    event.status = "PENDING"
                    delay = min(3600, (2**event.attempts) + random.uniform(0, 1))
                    event.available_at = datetime.now(UTC) + timedelta(seconds=delay)
                await session.commit()
            logger.exception("outbox_event_failed", event_id=str(event.id) if event else None)
        return True


async def worker_loop() -> None:
    logger.info("outbox_worker_started", worker_id=worker_id)
    loop = asyncio.get_running_loop()
    last_digest_check = 0.0
    while True:
        write_heartbeat()
        current_tick = loop.time()
        if current_tick - last_digest_check >= settings.digest_scheduler_check_seconds:
            async with SessionLocal() as session:
                scheduled = await schedule_due_digest_events(session, settings=settings)
                if scheduled:
                    logger.info("operational_digests_scheduled", count=scheduled)
            last_digest_check = current_tick
        processed = await process_once()
        if not processed:
            await asyncio.sleep(settings.outbox_poll_seconds)


def run() -> None:
    asyncio.run(worker_loop())


if __name__ == "__main__":
    run()
