import uuid
from datetime import UTC, date, datetime
from typing import Literal, cast
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_farm_scope
from poultry_fieldops.assistant.digests import create_digest_notification
from poultry_fieldops.assistant.service import execute_intent
from poultry_fieldops.assistant.services import IntentExtractionService
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.config import get_settings
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context
from poultry_fieldops.integrations.language_models import build_language_model_provider
from poultry_fieldops.models import Alert, AlertEvent
from poultry_fieldops.work_management.service import (
    create_action_plan_record,
    create_target_notification,
    schedule_technical_visit,
)

router = APIRouter(prefix="/assistant", tags=["assistant"])
settings = get_settings()
language_model_provider = build_language_model_provider(settings)
intent_extraction_service = IntentExtractionService(language_model_provider)


class AssistantQuery(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AssistantActionConfirm(BaseModel):
    intent: Literal["acknowledge_alert", "create_task", "schedule_visit"]
    confirmed: Literal[True]
    reason: str = Field(min_length=3, max_length=1000)
    alert_id: uuid.UUID | None = None
    farm_id: uuid.UUID | None = None
    technician_id: uuid.UUID | None = None
    scheduled_for: datetime | None = None
    notes: str | None = Field(default=None, max_length=5000)
    occurrence_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, min_length=3, max_length=5000)
    responsible_id: uuid.UUID | None = None
    due_at: datetime | None = None


@router.post("/query")
async def query_assistant(
    payload: AssistantQuery,
    request: Request,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    local_today = datetime.now(ZoneInfo(settings.local_timezone)).date()
    extracted = await intent_extraction_service.extract(payload.message, local_today)
    response, data = await execute_intent(session, context, extracted)
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="assistant.queried",
        entity_type="operational_assistant",
        entity_id=None,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"intent": extracted.intent, "confidence": extracted.confidence},
    )
    await session.commit()
    return {
        "intent": extracted.intent,
        "parameters": extracted.parameters,
        "confidence": extracted.confidence,
        "response": response,
        "data": data,
        "requires_confirmation": extracted.intent
        in {"acknowledge_alert", "create_task", "schedule_visit"},
    }


@router.post("/actions/confirm")
async def confirm_assistant_action(
    payload: AssistantActionConfirm,
    request: Request,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    correlation_id = request.state.correlation_id
    if payload.intent == "acknowledge_alert":
        if not context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado."
            )
        if payload.alert_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Alerta obrigatório."
            )
        alert = await session.scalar(
            select(Alert).where(
                Alert.id == payload.alert_id,
                Alert.organization_id == context.organization_id,
            )
        )
        if alert is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Alerta não encontrado."
            )
        if alert.farm_id is not None:
            await resolve_farm_scope(session, context, alert.farm_id)
        if alert.status == "RESOLVED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Alerta já resolvido.")
        if alert.acknowledged_at is None:
            alert.status = "ACKNOWLEDGED"
            alert.acknowledged_by = context.user_id
            alert.acknowledged_at = datetime.now(UTC)
            session.add(
                AlertEvent(
                    organization_id=context.organization_id,
                    alert_id=alert.id,
                    event_type="ACKNOWLEDGED",
                    details={"reason": payload.reason, "source": "ASSISTANT"},
                    created_by=context.user_id,
                )
            )
        entity_id = alert.id
        result: dict[str, object] = {
            "alert_id": alert.id,
            "status": alert.status,
            "acknowledged_at": alert.acknowledged_at,
        }
    elif payload.intent == "schedule_visit":
        if not context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado."
            )
        if (
            payload.farm_id is None
            or payload.technician_id is None
            or payload.scheduled_for is None
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Granja, técnico e data são obrigatórios.",
            )
        if context.has_any_role("TECHNICIAN") and not context.has_any_role("ADMIN", "MANAGER"):
            if payload.technician_id != context.user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Técnico só pode agendar visita para si.",
                )
        visit = await schedule_technical_visit(
            session,
            context=context,
            farm_id=payload.farm_id,
            technician_id=payload.technician_id,
            scheduled_for=payload.scheduled_for,
            notes=payload.notes,
        )
        await create_target_notification(
            session,
            context=context,
            target_user_id=visit.technician_id,
            notification_type="VISIT_SCHEDULED",
            category="visitas",
            title="Visita técnica agendada",
            description=f"Visita programada para {visit.scheduled_for.isoformat()}.",
            action_url="/work/visits",
            deduplication_key=f"visit:{visit.id}",
            correlation_id=correlation_id,
        )
        entity_id = visit.id
        result = {
            "visit_id": visit.id,
            "status": visit.status,
            "scheduled_for": visit.scheduled_for,
        }
    else:
        if not context.has_any_role("ADMIN", "MANAGER", "TECHNICIAN"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado."
            )
        if payload.title is None or payload.description is None or payload.responsible_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Título, descrição e responsável são obrigatórios.",
            )
        plan = await create_action_plan_record(
            session,
            context=context,
            title=payload.title,
            description=payload.description,
            responsible_id=payload.responsible_id,
            due_at=payload.due_at,
            occurrence_id=payload.occurrence_id,
        )
        await create_target_notification(
            session,
            context=context,
            target_user_id=plan.responsible_id,
            notification_type="ACTION_PLAN_CREATED",
            category="tarefas",
            title=plan.title,
            description=plan.description,
            action_url="/work/action-plans",
            deduplication_key=f"action-plan:{plan.id}",
            correlation_id=correlation_id,
        )
        entity_id = plan.id
        result = {
            "action_plan_id": plan.id,
            "status": plan.status,
            "responsible_id": plan.responsible_id,
        }

    audit_result = cast(dict[str, object], jsonable_encoder(result))
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action=f"assistant_action.{payload.intent}",
        entity_type=payload.intent,
        entity_id=entity_id,
        source="ASSISTANT",
        correlation_id=correlation_id,
        after=audit_result,
        reason=payload.reason,
    )
    await session.commit()
    return {"confirmed": True, "intent": payload.intent, "result": result}


@router.post("/digests/{digest_type}")
async def create_digest(
    digest_type: Literal["MORNING", "MIDDAY", "EVENING", "WEEKLY"],
    request: Request,
    target_date: date | None = None,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    selected_date = target_date or datetime.now(ZoneInfo(settings.local_timezone)).date()
    notification, content, result = await create_digest_notification(
        session,
        context=context,
        digest_type=digest_type,
        target_date=selected_date,
        correlation_id=request.state.correlation_id,
    )
    if result == "already_created" and notification is not None:
        return {
            "created": False,
            "reason": result,
            "notification_id": notification.id,
            "content": notification.description,
        }
    if result == "empty_digest" or notification is None or content is None:
        await session.rollback()
        return {"created": False, "reason": "empty_digest"}
    digest_id = uuid.UUID(str(notification.metadata_json["digest_id"]))
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="operational_digest.created",
        entity_type="operational_digest",
        entity_id=digest_id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"digest_type": digest_type, "target_date": selected_date.isoformat()},
    )
    await session.commit()
    return {
        "created": True,
        "digest_id": digest_id,
        "content": content,
        "notification_id": notification.id,
    }
