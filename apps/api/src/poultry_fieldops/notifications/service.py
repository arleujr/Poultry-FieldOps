import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import (
    Alert,
    Notification,
    NotificationPreference,
    Role,
    User,
    UserFarmAssignment,
    UserRole,
)
from poultry_fieldops.outbox.service import enqueue_event


def channels_for_severity(severity: str) -> list[str]:
    return {
        "CRITICAL": ["IN_APP", "WEB_PUSH", "WHATSAPP"],
        "HIGH": ["IN_APP", "WEB_PUSH"],
        "ATTENTION": ["IN_APP", "DIGEST"],
        "INFO": ["IN_APP", "DIGEST"],
    }.get(severity, ["IN_APP"])


class NotificationOrchestrator:
    async def resolve_recipients(
        self,
        session: AsyncSession,
        *,
        organization_id: uuid.UUID,
        target_roles: list[str],
        team_id: uuid.UUID | None,
        farm_id: uuid.UUID | None,
    ) -> list[User]:
        query = (
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                User.organization_id == organization_id,
                User.active.is_(True),
                Role.code.in_(target_roles),
            )
            .distinct()
        )
        if team_id is not None:
            query = query.where((User.team_id == team_id) | (Role.code.in_(["ADMIN"])))
        users = list((await session.scalars(query)).all())
        if farm_id is None:
            return users
        assigned_user_ids = set(
            (
                await session.scalars(
                    select(UserFarmAssignment.user_id).where(
                        UserFarmAssignment.organization_id == organization_id,
                        UserFarmAssignment.farm_id == farm_id,
                    )
                )
            ).all()
        )
        admin_user_ids = set(
            (
                await session.scalars(
                    select(UserRole.user_id)
                    .join(Role, Role.id == UserRole.role_id)
                    .where(
                        UserRole.organization_id == organization_id,
                        Role.code == "ADMIN",
                    )
                )
            ).all()
        )
        return [
            user
            for user in users
            if user.id in assigned_user_ids or user.team_id == team_id or user.id in admin_user_ids
        ]

    async def channels_for_user(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        category: str,
        severity: str,
    ) -> list[str]:
        preference = await session.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id,
                NotificationPreference.category == category,
            )
        )
        if preference is None:
            return channels_for_severity(severity)
        if not preference.enabled:
            return ["IN_APP"] if severity == "CRITICAL" else []
        configured = [
            channel
            for channel in preference.channels
            if channel in {"IN_APP", "WEB_PUSH", "WHATSAPP", "DIGEST"}
        ]
        if severity == "CRITICAL" and "IN_APP" not in configured:
            configured.insert(0, "IN_APP")
        return configured

    async def create_alert_notifications(
        self,
        session: AsyncSession,
        *,
        alert: Alert,
        target_roles: list[str],
        correlation_id: str,
    ) -> list[Notification]:
        recipients = await self.resolve_recipients(
            session,
            organization_id=alert.organization_id,
            target_roles=target_roles,
            team_id=alert.team_id,
            farm_id=alert.farm_id,
        )
        created: list[Notification] = []
        deduplication_key = f"alert:{alert.id}"
        for user in recipients:
            existing = await session.scalar(
                select(Notification).where(
                    Notification.organization_id == alert.organization_id,
                    Notification.target_user_id == user.id,
                    Notification.deduplication_key == deduplication_key,
                )
            )
            if existing is not None:
                continue
            channels = await self.channels_for_user(
                session,
                user_id=user.id,
                category=alert.category,
                severity=alert.severity,
            )
            if not channels:
                continue
            notification = Notification(
                organization_id=alert.organization_id,
                team_id=alert.team_id,
                farm_id=alert.farm_id,
                poultry_house_id=alert.poultry_house_id,
                flock_id=alert.flock_id,
                target_user_id=user.id,
                type="ALERT_CREATED",
                category="alertas críticos" if alert.severity == "CRITICAL" else "alertas",
                title=alert.title,
                description=alert.description,
                severity=alert.severity,
                channels=channels,
                action_url=f"/alerts/{alert.id}",
                metadata_json={"alert_id": str(alert.id)},
                deduplication_key=deduplication_key,
            )
            session.add(notification)
            await session.flush()
            await enqueue_event(
                session,
                organization_id=alert.organization_id,
                event_type="notification.created",
                aggregate_type="notification",
                aggregate_id=notification.id,
                payload={"notification_id": str(notification.id)},
                correlation_id=correlation_id,
                idempotency_key=f"notification-created:{notification.id}",
            )
            created.append(notification)
        return created


notification_orchestrator = NotificationOrchestrator()


async def resolve_recipients(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    target_roles: list[str],
    team_id: uuid.UUID | None,
    farm_id: uuid.UUID | None,
) -> list[User]:
    return await notification_orchestrator.resolve_recipients(
        session,
        organization_id=organization_id,
        target_roles=target_roles,
        team_id=team_id,
        farm_id=farm_id,
    )


async def user_has_role(session: AsyncSession, user_id: uuid.UUID, role_code: str) -> bool:
    return (
        await session.scalar(
            select(Role.id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id, Role.code == role_code)
        )
        is not None
    )


async def create_alert_notifications(
    session: AsyncSession,
    *,
    alert: Alert,
    target_roles: list[str],
    correlation_id: str,
) -> list[Notification]:
    return await notification_orchestrator.create_alert_notifications(
        session,
        alert=alert,
        target_roles=target_roles,
        correlation_id=correlation_id,
    )


async def mark_notification_read(
    session: AsyncSession, notification: Notification, acknowledge: bool = False
) -> None:
    now = datetime.now(UTC)
    notification.read_at = notification.read_at or now
    if acknowledge:
        notification.acknowledged_at = notification.acknowledged_at or now
    await session.commit()
