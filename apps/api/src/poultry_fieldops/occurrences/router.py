import hashlib
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_farm_scope, resolve_flock_scope
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.config import get_settings
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.media.storage import (
    build_storage_provider,
    create_thumbnail,
    media_storage_key,
)
from poultry_fieldops.media.validation import validate_media_file
from poultry_fieldops.models import (
    Farm,
    Flock,
    MediaObject,
    Occurrence,
    OccurrenceComment,
    OccurrenceMedia,
    PoultryHouse,
    User,
)
from poultry_fieldops.occurrences.schemas import (
    ManualTranscriptionCreate,
    OccurrenceCommentCreate,
    OccurrenceCreate,
    OccurrenceRead,
    OccurrenceStatusUpdate,
)
from poultry_fieldops.outbox.service import enqueue_event

router = APIRouter(prefix="/occurrences", tags=["occurrences"])
settings = get_settings()
storage = build_storage_provider(settings)


async def get_occurrence(
    session: AsyncSession, context: AuthContext, occurrence_id: uuid.UUID
) -> Occurrence:
    occurrence = await session.scalar(
        select(Occurrence).where(
            Occurrence.id == occurrence_id,
            Occurrence.organization_id == context.organization_id,
        )
    )
    if occurrence is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Ocorrência não encontrada."
        )
    await resolve_farm_scope(session, context, occurrence.farm_id)
    return occurrence


@router.post("", response_model=OccurrenceRead, status_code=status.HTTP_201_CREATED)
async def create_occurrence(
    payload: OccurrenceCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> Occurrence:
    farm = await resolve_farm_scope(session, context, payload.farm_id)
    if payload.flock_id is not None:
        _flock, house, scoped_farm = await resolve_flock_scope(session, context, payload.flock_id)
        if scoped_farm.id != farm.id or (
            payload.poultry_house_id and payload.poultry_house_id != house.id
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Lote incompatível."
            )
    occurrence = Occurrence(
        organization_id=context.organization_id,
        team_id=farm.team_id,
        farm_id=farm.id,
        poultry_house_id=payload.poultry_house_id,
        flock_id=payload.flock_id,
        category=payload.category,
        perceived_urgency="UNCLASSIFIED",
        status="AWAITING_TECHNICIAN" if context.has_any_role("FARM_WORKER") else "OPEN",
        description=payload.description,
        source=payload.source,
        created_by=context.user_id,
    )
    session.add(occurrence)
    await session.flush()
    await enqueue_event(
        session,
        organization_id=context.organization_id,
        event_type="occurrence.opened",
        aggregate_type="occurrence",
        aggregate_id=occurrence.id,
        payload={"occurrence_id": str(occurrence.id)},
        correlation_id=request.state.correlation_id,
        idempotency_key=f"occurrence-opened:{occurrence.id}",
    )
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="occurrence.created",
        entity_type="occurrence",
        entity_id=occurrence.id,
        source=payload.source,
        correlation_id=request.state.correlation_id,
        after={"status": occurrence.status, "category": occurrence.category},
    )
    await session.commit()
    await session.refresh(occurrence)
    return occurrence


@router.get("")
async def list_occurrences(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    query = (
        select(Occurrence, Farm, PoultryHouse, Flock, User)
        .join(Farm, Farm.id == Occurrence.farm_id)
        .outerjoin(PoultryHouse, PoultryHouse.id == Occurrence.poultry_house_id)
        .outerjoin(Flock, Flock.id == Occurrence.flock_id)
        .join(User, User.id == Occurrence.created_by)
        .where(Occurrence.organization_id == context.organization_id)
    )
    if context.has_any_role("MANAGER") and context.team_id is not None:
        query = query.where(Occurrence.team_id == context.team_id)
    elif not context.has_any_role("ADMIN"):
        query = query.where(Occurrence.farm_id.in_(context.farm_ids))
    rows = list(
        (await session.execute(query.order_by(Occurrence.created_at.desc()).limit(100))).all()
    )
    return [
        {
            "id": occurrence.id,
            "farm_id": occurrence.farm_id,
            "farm_name": farm.name,
            "poultry_house_id": occurrence.poultry_house_id,
            "poultry_house_name": house.name if house else None,
            "flock_id": occurrence.flock_id,
            "flock_code": flock.code if flock else None,
            "category": occurrence.category,
            "status": occurrence.status,
            "description": occurrence.description,
            "created_by_name": creator.full_name,
            "created_at": occurrence.created_at,
        }
        for occurrence, farm, house, flock, creator in rows
    ]


@router.post("/{occurrence_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_comment(
    occurrence_id: uuid.UUID,
    payload: OccurrenceCommentCreate,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    occurrence = await get_occurrence(session, context, occurrence_id)
    comment = OccurrenceComment(
        organization_id=context.organization_id,
        occurrence_id=occurrence.id,
        body=payload.body,
        visibility=payload.visibility,
        created_by=context.user_id,
    )
    session.add(comment)
    await session.commit()
    return {"id": comment.id, "created_at": comment.created_at}


@router.patch("/{occurrence_id}/status")
async def update_status(
    occurrence_id: uuid.UUID,
    payload: OccurrenceStatusUpdate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    occurrence = await get_occurrence(session, context, occurrence_id)
    previous = occurrence.status
    occurrence.status = payload.status
    if payload.status in {"RESOLVED", "CLOSED"}:
        occurrence.closed_at = datetime.now(UTC)
    elif payload.status == "REOPENED":
        occurrence.closed_at = None
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="occurrence.status_changed",
        entity_type="occurrence",
        entity_id=occurrence.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"status": previous},
        after={"status": occurrence.status},
        reason=payload.reason,
    )
    await session.commit()
    return {"id": occurrence.id, "status": occurrence.status}


@router.post("/{occurrence_id}/media", status_code=status.HTTP_201_CREATED)
async def upload_media(
    occurrence_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    occurrence = await get_occurrence(session, context, occurrence_id)
    content = await file.read(settings.max_upload_bytes + 1)
    try:
        validated = validate_media_file(
            file.filename or "upload.bin", content, settings.max_upload_bytes
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    digest = hashlib.sha256(content).hexdigest()
    key = media_storage_key(
        context.organization_id, file.filename or f"upload.{validated.extension}"
    )
    await storage.put(key, content, validated.mime_type)
    thumbnail_key: str | None = None
    if validated.media_kind == "image":
        thumbnail = create_thumbnail(content)
        thumbnail_key = f"{key}.thumb.{thumbnail.extension}"
        await storage.put(thumbnail_key, thumbnail.content, thumbnail.mime_type)
    media = MediaObject(
        organization_id=context.organization_id,
        storage_key=key,
        thumbnail_key=thumbnail_key,
        original_filename=file.filename or "upload",
        mime_type=validated.mime_type,
        size_bytes=len(content),
        sha256=digest,
        media_kind=validated.media_kind,
        created_by=context.user_id,
    )
    session.add(media)
    await session.flush()
    association = OccurrenceMedia(
        organization_id=context.organization_id,
        occurrence_id=occurrence.id,
        media_id=media.id,
    )
    session.add(association)
    if validated.media_kind == "audio":
        await enqueue_event(
            session,
            organization_id=context.organization_id,
            event_type="media.transcription.requested",
            aggregate_type="media",
            aggregate_id=media.id,
            payload={"media_id": str(media.id), "occurrence_media_id": str(association.id)},
            correlation_id=request.state.correlation_id,
            idempotency_key=f"transcription-requested:{media.id}",
        )
    await session.commit()
    return {
        "id": media.id,
        "media_kind": media.media_kind,
        "mime_type": media.mime_type,
        "url": await storage.signed_url(media.storage_key),
        "thumbnail_url": await storage.signed_url(media.thumbnail_key)
        if media.thumbnail_key
        else None,
    }


@router.post("/{occurrence_id}/media/{media_id}/manual-transcription")
async def add_manual_transcription(
    occurrence_id: uuid.UUID,
    media_id: uuid.UUID,
    payload: ManualTranscriptionCreate,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN", "FARM_WORKER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    occurrence = await get_occurrence(session, context, occurrence_id)
    association = await session.scalar(
        select(OccurrenceMedia).where(
            OccurrenceMedia.occurrence_id == occurrence.id,
            OccurrenceMedia.media_id == media_id,
            OccurrenceMedia.organization_id == context.organization_id,
        )
    )
    if association is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mídia não encontrada.")
    association.manual_transcription = payload.text
    await session.commit()
    return {"media_id": media_id, "manual_transcription": payload.text}
