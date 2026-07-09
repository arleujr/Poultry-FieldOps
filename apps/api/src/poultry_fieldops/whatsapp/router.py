import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.config import get_settings
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import require_roles
from poultry_fieldops.models import InboundMessage, User
from poultry_fieldops.outbox.service import enqueue_event
from poultry_fieldops.whatsapp.provider import ParsedWhatsAppEvent, build_whatsapp_provider
from poultry_fieldops.whatsapp.service import process_inbound_message, store_inbound_event

router = APIRouter(tags=["whatsapp"])
settings = get_settings()
provider = build_whatsapp_provider(settings)


class SimulationRequest(BaseModel):
    sender_phone: str = Field(min_length=8, max_length=32)
    text: str = Field(min_length=1, max_length=4000)
    provider_message_id: str | None = None


@router.get("/webhooks/whatsapp", response_class=PlainTextResponse)
async def verify_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> str:
    try:
        return provider.verify_webhook(mode, token, challenge)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Webhook inválido."
        ) from exc


@router.post("/webhooks/whatsapp", status_code=status.HTTP_202_ACCEPTED)
async def receive_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, int]:
    body = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if not provider.validate_signature(body, signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Assinatura inválida.")
    payload = await request.json()
    events = provider.parse_webhook_event(payload)
    accepted = 0
    for event in events:
        message = await store_inbound_event(session, event, request.state.correlation_id)
        if message.processing_status != "RECEIVED":
            continue
        user = await session.scalar(
            select(User).where(User.phone == event.sender_phone, User.active.is_(True))
        )
        if user is None:
            message.processing_status = "REJECTED"
            continue
        message.organization_id = user.organization_id
        message.user_id = user.id
        message.processing_status = "QUEUED"
        await enqueue_event(
            session,
            organization_id=user.organization_id,
            event_type="whatsapp.inbound",
            aggregate_type="inbound_message",
            aggregate_id=message.id,
            payload={"inbound_message_id": str(message.id)},
            correlation_id=request.state.correlation_id,
            idempotency_key=f"whatsapp-inbound:{message.provider_message_id}",
        )
        accepted += 1
    await session.commit()
    return {"accepted": accepted}


@router.post("/api/v1/integrations/whatsapp/simulate")
async def simulate_message(
    payload: SimulationRequest,
    request: Request,
    _context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    event = ParsedWhatsAppEvent(
        provider_message_id=payload.provider_message_id or f"simulation-{uuid.uuid4()}",
        sender_phone=payload.sender_phone,
        recipient_phone="demo-number",
        timestamp=datetime.now(UTC),
        message_type="text",
        text=payload.text,
        media_id=None,
        raw_payload={"type": "simulation", "text": payload.text},
    )
    message = await store_inbound_event(session, event, request.state.correlation_id)
    await session.commit()
    response = await process_inbound_message(
        session,
        provider,
        message,
        request.state.correlation_id,
    )
    return {"message_id": message.id, "response": response, "status": message.processing_status}


@router.get("/api/v1/integrations/whatsapp/messages")
async def list_messages(
    _context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    rows = (
        await session.scalars(
            select(InboundMessage)
            .where(InboundMessage.organization_id == _context.organization_id)
            .order_by(InboundMessage.created_at.desc())
            .limit(50)
        )
    ).all()
    return [
        {
            "id": row.id,
            "sender_phone": row.sender_phone,
            "message_type": row.message_type,
            "content": row.normalized_content,
            "processing_status": row.processing_status,
            "created_at": row.created_at,
        }
        for row in rows
    ]
