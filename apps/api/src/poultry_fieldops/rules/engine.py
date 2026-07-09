import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import (
    Alert,
    AlertEvent,
    AlertRule,
    DailyRecord,
    Farm,
    Flock,
    PoultryHouse,
)
from poultry_fieldops.notifications.service import create_alert_notifications


async def evaluate_daily_record(
    session: AsyncSession,
    *,
    daily_record_id: uuid.UUID,
    correlation_id: str,
) -> list[Alert]:
    row = (
        await session.execute(
            select(DailyRecord, Flock, PoultryHouse, Farm)
            .join(Flock, Flock.id == DailyRecord.flock_id)
            .join(PoultryHouse, PoultryHouse.id == DailyRecord.poultry_house_id)
            .join(Farm, Farm.id == PoultryHouse.farm_id)
            .where(DailyRecord.id == daily_record_id)
        )
    ).one_or_none()
    if row is None:
        return []
    record, flock, house, farm = row
    rules = list(
        (
            await session.scalars(
                select(AlertRule).where(
                    AlertRule.organization_id == record.organization_id,
                    AlertRule.enabled.is_(True),
                    AlertRule.effective_from <= record.record_date,
                    (AlertRule.effective_to.is_(None))
                    | (AlertRule.effective_to >= record.record_date),
                )
            )
        ).all()
    )
    created: list[Alert] = []
    for rule in rules:
        measured_value = await measure_rule(session, rule, record, flock)
        if measured_value is None or not compare(measured_value, rule.operator, rule.threshold):
            continue
        deduplication_key = f"{rule.code}:{flock.id}:{record.record_date.isoformat()}"
        existing = await session.scalar(
            select(Alert).where(
                Alert.organization_id == record.organization_id,
                Alert.deduplication_key == deduplication_key,
            )
        )
        if existing is not None:
            continue
        alert = Alert(
            organization_id=record.organization_id,
            team_id=farm.team_id,
            farm_id=farm.id,
            poultry_house_id=house.id,
            flock_id=flock.id,
            rule_id=rule.id,
            severity=rule.severity,
            category=rule.category,
            title=rule.name,
            description=(
                f"A regra {rule.code} foi acionada. Valor observado: {measured_value} "
                f"{rule.threshold_unit}; limite: {rule.threshold} {rule.threshold_unit}."
            ),
            deduplication_key=deduplication_key,
            requires_acknowledgement=rule.severity == "CRITICAL" or rule.regulatory_flag,
            metadata_json={
                "measured_value": str(measured_value),
                "threshold": str(rule.threshold),
                "rule_version": rule.rule_version,
                "regulatory_flag": rule.regulatory_flag,
                "external_notification": False,
            },
        )
        session.add(alert)
        await session.flush()
        session.add(
            AlertEvent(
                organization_id=record.organization_id,
                alert_id=alert.id,
                event_type="CREATED",
                details={"daily_record_id": str(record.id), "measured_value": str(measured_value)},
            )
        )
        await create_alert_notifications(
            session,
            alert=alert,
            target_roles=rule.target_roles,
            correlation_id=correlation_id,
        )
        created.append(alert)
    await session.commit()
    return created


async def measure_rule(
    session: AsyncSession,
    rule: AlertRule,
    record: DailyRecord,
    flock: Flock,
) -> Decimal | None:
    if rule.code == "MG_CUMULATIVE_MORTALITY_10_PERCENT":
        total = await session.scalar(
            select(func.coalesce(func.sum(DailyRecord.mortality_count), 0)).where(
                DailyRecord.organization_id == record.organization_id,
                DailyRecord.flock_id == record.flock_id,
                DailyRecord.confirmation_status == "CONFIRMED",
                DailyRecord.record_date <= record.record_date,
            )
        )
        return (Decimal(int(total or 0)) / Decimal(flock.initial_bird_count)) * Decimal(100)
    if rule.code == "MORTALITY_WINDOW_72H":
        total = await session.scalar(
            select(func.coalesce(func.sum(DailyRecord.mortality_count), 0)).where(
                DailyRecord.organization_id == record.organization_id,
                DailyRecord.flock_id == record.flock_id,
                DailyRecord.confirmation_status == "CONFIRMED",
                DailyRecord.record_date >= record.record_date - timedelta(days=2),
                DailyRecord.record_date <= record.record_date,
            )
        )
        return Decimal(int(total or 0))
    if rule.code == "daily_mortality_absolute_limit":
        return Decimal(record.mortality_count or 0)
    if rule.code == "feed_stock_below_threshold":
        return Decimal(record.feed_stock_kg) if record.feed_stock_kg is not None else None
    if rule.code == "inconsistent_live_bird_count":
        return Decimal(record.estimated_live_birds or 0)
    return None


def compare(value: Decimal, operator: str, threshold: Decimal) -> bool:
    operations = {
        ">": value > threshold,
        ">=": value >= threshold,
        "<": value < threshold,
        "<=": value <= threshold,
        "==": value == threshold,
        "!=": value != threshold,
    }
    return operations.get(operator, False)
