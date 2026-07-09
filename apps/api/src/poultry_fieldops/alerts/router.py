from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.access import resolve_farm_scope
from poultry_fieldops.assistant.service import scoped_farms_query
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context, require_roles
from poultry_fieldops.models import Alert, AlertEvent, AlertRule, Farm, Notification

alerts_router = APIRouter(prefix="/alerts", tags=["alerts"])
rules_router = APIRouter(prefix="/rules", tags=["rules"])


class AlertAction(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class AlertRuleCreate(BaseModel):
    code: str = Field(min_length=3, max_length=100, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=3, max_length=5000)
    category: Literal["OPERATIONAL", "SANITARY", "REGULATORY", "FEED", "DATA_QUALITY"]
    metric: str = Field(min_length=2, max_length=80)
    operator: Literal[">", ">=", "<", "<=", "=="]
    threshold: Decimal
    threshold_unit: str = Field(min_length=1, max_length=30)
    time_window: str | None = Field(default=None, max_length=40)
    comparison_period: str | None = Field(default=None, max_length=40)
    severity: Literal["INFO", "ATTENTION", "HIGH", "CRITICAL"]
    target_roles: list[str] = Field(min_length=1)
    jurisdiction: str | None = Field(default=None, max_length=30)
    source_reference: str | None = Field(default=None, max_length=5000)
    effective_from: date
    effective_to: date | None = None
    enabled: bool = True
    regulatory_flag: bool = False
    parameters: dict[str, object] = Field(default_factory=dict)


class AlertRuleVersionCreate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, min_length=3, max_length=5000)
    operator: Literal[">", ">=", "<", "<=", "=="] | None = None
    threshold: Decimal | None = None
    threshold_unit: str | None = Field(default=None, min_length=1, max_length=30)
    time_window: str | None = Field(default=None, max_length=40)
    comparison_period: str | None = Field(default=None, max_length=40)
    severity: Literal["INFO", "ATTENTION", "HIGH", "CRITICAL"] | None = None
    target_roles: list[str] | None = None
    jurisdiction: str | None = Field(default=None, max_length=30)
    source_reference: str | None = Field(default=None, max_length=5000)
    effective_from: date
    effective_to: date | None = None
    enabled: bool = True
    regulatory_flag: bool | None = None
    parameters: dict[str, object] | None = None


class AlertRuleStatusUpdate(BaseModel):
    enabled: bool
    reason: str = Field(min_length=3, max_length=1000)


async def _alert_in_scope(
    session: AsyncSession,
    context: AuthContext,
    alert_id: uuid.UUID,
) -> Alert:
    alert = await session.scalar(
        select(Alert).where(
            Alert.id == alert_id,
            Alert.organization_id == context.organization_id,
        )
    )
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alerta não encontrado.")
    if alert.farm_id is not None:
        await resolve_farm_scope(session, context, alert.farm_id)
    return alert


def serialize_rule(rule: AlertRule) -> dict[str, object]:
    return {
        "id": rule.id,
        "code": rule.code,
        "name": rule.name,
        "description": rule.description,
        "category": rule.category,
        "metric": rule.metric,
        "operator": rule.operator,
        "threshold": str(rule.threshold),
        "threshold_unit": rule.threshold_unit,
        "time_window": rule.time_window,
        "comparison_period": rule.comparison_period,
        "severity": rule.severity,
        "target_roles": rule.target_roles,
        "jurisdiction": rule.jurisdiction,
        "source_reference": rule.source_reference,
        "effective_from": rule.effective_from,
        "effective_to": rule.effective_to,
        "rule_version": rule.rule_version,
        "enabled": rule.enabled,
        "regulatory_flag": rule.regulatory_flag,
        "parameters": rule.parameters,
    }


@alerts_router.get("")
async def list_alerts(
    severity: str | None = None,
    alert_status: str | None = None,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    query = select(Alert).where(Alert.organization_id == context.organization_id)
    if not context.has_any_role("ADMIN", "MANAGER"):
        query = query.where(Alert.farm_id.in_(farm_ids))
    if severity:
        query = query.where(Alert.severity == severity)
    if alert_status:
        query = query.where(Alert.status == alert_status)
    rows = list((await session.scalars(query.order_by(Alert.created_at.desc()).limit(200))).all())
    return [
        {
            "id": row.id,
            "team_id": row.team_id,
            "farm_id": row.farm_id,
            "poultry_house_id": row.poultry_house_id,
            "flock_id": row.flock_id,
            "rule_id": row.rule_id,
            "severity": row.severity,
            "category": row.category,
            "title": row.title,
            "description": row.description,
            "status": row.status,
            "requires_acknowledgement": row.requires_acknowledgement,
            "acknowledged_at": row.acknowledged_at,
            "resolved_at": row.resolved_at,
            "metadata": row.metadata_json,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@alerts_router.get("/{alert_id}")
async def get_alert(
    alert_id: uuid.UUID,
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    alert = await _alert_in_scope(session, context, alert_id)
    events = list(
        (
            await session.scalars(
                select(AlertEvent)
                .where(AlertEvent.alert_id == alert.id)
                .order_by(AlertEvent.created_at)
            )
        ).all()
    )
    return {
        "id": alert.id,
        "severity": alert.severity,
        "category": alert.category,
        "title": alert.title,
        "description": alert.description,
        "status": alert.status,
        "requires_acknowledgement": alert.requires_acknowledgement,
        "acknowledged_by": alert.acknowledged_by,
        "acknowledged_at": alert.acknowledged_at,
        "resolved_by": alert.resolved_by,
        "resolved_at": alert.resolved_at,
        "metadata": alert.metadata_json,
        "events": [
            {
                "id": event.id,
                "event_type": event.event_type,
                "details": event.details,
                "created_by": event.created_by,
                "created_at": event.created_at,
            }
            for event in events
        ],
    }


@alerts_router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: uuid.UUID,
    payload: AlertAction,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    alert = await _alert_in_scope(session, context, alert_id)
    if alert.status == "RESOLVED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Alerta já resolvido.")
    if alert.acknowledged_at is None:
        alert.acknowledged_by = context.user_id
        alert.acknowledged_at = datetime.now(UTC)
        alert.status = "ACKNOWLEDGED"
        session.add(
            AlertEvent(
                organization_id=context.organization_id,
                alert_id=alert.id,
                event_type="ACKNOWLEDGED",
                details={"reason": payload.reason},
                created_by=context.user_id,
            )
        )
        await write_audit(
            session,
            organization_id=context.organization_id,
            actor_user_id=context.user_id,
            action="alert.acknowledged",
            entity_type="alert",
            entity_id=alert.id,
            source="APP",
            correlation_id=request.state.correlation_id,
            after={"status": alert.status},
            reason=payload.reason,
        )
        await session.commit()
    return {"id": alert.id, "status": alert.status, "acknowledged_at": alert.acknowledged_at}


@alerts_router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id: uuid.UUID,
    payload: AlertAction,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    alert = await _alert_in_scope(session, context, alert_id)
    if alert.status != "RESOLVED":
        alert.status = "RESOLVED"
        alert.resolved_by = context.user_id
        alert.resolved_at = datetime.now(UTC)
        session.add(
            AlertEvent(
                organization_id=context.organization_id,
                alert_id=alert.id,
                event_type="RESOLVED",
                details={"reason": payload.reason},
                created_by=context.user_id,
            )
        )
        notifications = list(
            (
                await session.scalars(
                    select(Notification).where(
                        Notification.organization_id == context.organization_id,
                        Notification.metadata_json["alert_id"].as_string() == str(alert.id),
                    )
                )
            ).all()
        )
        for notification in notifications:
            notification.resolved_at = alert.resolved_at
        await write_audit(
            session,
            organization_id=context.organization_id,
            actor_user_id=context.user_id,
            action="alert.resolved",
            entity_type="alert",
            entity_id=alert.id,
            source="APP",
            correlation_id=request.state.correlation_id,
            after={"status": alert.status},
            reason=payload.reason,
        )
        await session.commit()
    return {"id": alert.id, "status": alert.status, "resolved_at": alert.resolved_at}


@rules_router.get("")
async def list_rules(
    include_disabled: bool = True,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER", "TECHNICIAN")),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    query = select(AlertRule).where(AlertRule.organization_id == context.organization_id)
    if not include_disabled:
        query = query.where(AlertRule.enabled.is_(True))
    rules = list(
        (await session.scalars(query.order_by(AlertRule.code, AlertRule.rule_version.desc()))).all()
    )
    return [serialize_rule(rule) for rule in rules]


@rules_router.post("", status_code=status.HTTP_201_CREATED)
async def create_rule(
    payload: AlertRuleCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    if payload.effective_to is not None and payload.effective_to < payload.effective_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Período de vigência inválido.",
        )
    if payload.regulatory_flag and not payload.source_reference:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Regra regulatória exige referência de origem.",
        )
    rule = AlertRule(
        organization_id=context.organization_id,
        **payload.model_dump(),
        rule_version=1,
        created_by=context.user_id,
    )
    session.add(rule)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Código e versão de regra já cadastrados.",
        ) from exc
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="alert_rule.created",
        entity_type="alert_rule",
        entity_id=rule.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        after={"code": rule.code, "rule_version": rule.rule_version},
    )
    await session.commit()
    return serialize_rule(rule)


@rules_router.post("/{rule_id}/versions", status_code=status.HTTP_201_CREATED)
async def create_rule_version(
    rule_id: uuid.UUID,
    payload: AlertRuleVersionCreate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    current = await session.scalar(
        select(AlertRule).where(
            AlertRule.id == rule_id,
            AlertRule.organization_id == context.organization_id,
        )
    )
    if current is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Regra não encontrada.")
    latest_version = (
        await session.scalar(
            select(AlertRule.rule_version)
            .where(
                AlertRule.organization_id == context.organization_id,
                AlertRule.code == current.code,
            )
            .order_by(AlertRule.rule_version.desc())
            .limit(1)
        )
        or current.rule_version
    )
    overrides = payload.model_dump(exclude_unset=True)
    values: dict[str, object] = {
        "name": current.name,
        "description": current.description,
        "category": current.category,
        "metric": current.metric,
        "operator": current.operator,
        "threshold": current.threshold,
        "threshold_unit": current.threshold_unit,
        "time_window": current.time_window,
        "comparison_period": current.comparison_period,
        "severity": current.severity,
        "target_roles": current.target_roles,
        "jurisdiction": current.jurisdiction,
        "source_reference": current.source_reference,
        "effective_from": payload.effective_from,
        "effective_to": payload.effective_to,
        "enabled": payload.enabled,
        "regulatory_flag": current.regulatory_flag,
        "parameters": current.parameters,
    }
    values.update(overrides)
    if bool(values["regulatory_flag"]) and not values.get("source_reference"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Regra regulatória exige referência de origem.",
        )
    current.enabled = False
    version = AlertRule(
        organization_id=context.organization_id,
        code=current.code,
        rule_version=int(latest_version) + 1,
        created_by=context.user_id,
        **values,
    )
    session.add(version)
    await session.flush()
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="alert_rule.version_created",
        entity_type="alert_rule",
        entity_id=version.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"previous_rule_id": str(current.id), "rule_version": current.rule_version},
        after={"rule_version": version.rule_version},
    )
    await session.commit()
    return serialize_rule(version)


@rules_router.patch("/{rule_id}/status")
async def update_rule_status(
    rule_id: uuid.UUID,
    payload: AlertRuleStatusUpdate,
    request: Request,
    context: AuthContext = Depends(require_roles("ADMIN", "MANAGER")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    rule = await session.scalar(
        select(AlertRule).where(
            AlertRule.id == rule_id,
            AlertRule.organization_id == context.organization_id,
        )
    )
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Regra não encontrada.")
    previous = rule.enabled
    rule.enabled = payload.enabled
    await write_audit(
        session,
        organization_id=context.organization_id,
        actor_user_id=context.user_id,
        action="alert_rule.status_changed",
        entity_type="alert_rule",
        entity_id=rule.id,
        source="APP",
        correlation_id=request.state.correlation_id,
        before={"enabled": previous},
        after={"enabled": rule.enabled},
        reason=payload.reason,
    )
    await session.commit()
    return {"id": rule.id, "enabled": rule.enabled}
