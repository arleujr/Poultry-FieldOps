from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import Alert, AlertRule, DailyRecord
from poultry_fieldops.rules.engine import evaluate_daily_record


async def test_cumulative_mortality_rule_and_alert_deduplication(
    session: AsyncSession, seeded: dict[str, object]
) -> None:
    org = seeded["org_a"]
    user = seeded["worker_a"]
    flock = seeded["flock_a"]
    house = seeded["house_a"]
    rule = AlertRule(
        organization_id=org.id,
        code="MG_CUMULATIVE_MORTALITY_10_PERCENT",
        name="Demo regulatory rule",
        description="Demo only",
        category="REGULATORY",
        metric="cumulative_mortality_percentage",
        operator=">=",
        threshold=Decimal("10"),
        threshold_unit="percent",
        severity="CRITICAL",
        target_roles=["MANAGER", "TECHNICIAN"],
        jurisdiction="MG",
        effective_from=date.today() - timedelta(days=30),
        rule_version=1,
        enabled=True,
        regulatory_flag=True,
        created_by=user.id,
    )
    record = DailyRecord(
        organization_id=org.id,
        flock_id=flock.id,
        poultry_house_id=house.id,
        record_date=date.today(),
        bird_age_days=10,
        mortality_count=100,
        cull_count=0,
        estimated_live_birds=900,
        source="APP",
        confirmation_status="CONFIRMED",
        client_generated_id=__import__("uuid").uuid4(),
        idempotency_key="rule-record-1",
        created_by=user.id,
    )
    session.add_all([rule, record])
    await session.commit()
    await evaluate_daily_record(session, daily_record_id=record.id, correlation_id="rule-test")
    await evaluate_daily_record(session, daily_record_id=record.id, correlation_id="rule-test-2")
    alerts = list((await session.scalars(select(Alert))).all())
    assert len(alerts) == 1
    assert alerts[0].severity == "CRITICAL"
    assert alerts[0].metadata_json["external_notification"] is False


async def test_disabled_rule_does_not_create_alert(
    session: AsyncSession, seeded: dict[str, object]
) -> None:
    org = seeded["org_a"]
    user = seeded["worker_a"]
    flock = seeded["flock_a"]
    house = seeded["house_a"]
    session.add(
        AlertRule(
            organization_id=org.id,
            code="daily_mortality_absolute_limit",
            name="Disabled",
            description="Disabled",
            category="OPERATIONAL",
            metric="daily_mortality_count",
            operator=">=",
            threshold=Decimal("1"),
            threshold_unit="birds",
            severity="HIGH",
            target_roles=["TECHNICIAN"],
            effective_from=date.today() - timedelta(days=1),
            rule_version=1,
            enabled=False,
            regulatory_flag=False,
            created_by=user.id,
        )
    )
    record = DailyRecord(
        organization_id=org.id,
        flock_id=flock.id,
        poultry_house_id=house.id,
        record_date=date.today(),
        bird_age_days=10,
        mortality_count=10,
        cull_count=0,
        estimated_live_birds=990,
        source="APP",
        confirmation_status="CONFIRMED",
        client_generated_id=__import__("uuid").uuid4(),
        idempotency_key="rule-record-disabled",
        created_by=user.id,
    )
    session.add(record)
    await session.commit()
    await evaluate_daily_record(session, daily_record_id=record.id, correlation_id="disabled")
    assert int(await session.scalar(select(func.count(Alert.id))) or 0) == 0
