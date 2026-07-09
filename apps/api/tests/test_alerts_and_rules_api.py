from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import Alert, AlertEvent, AlertRule
from tests.conftest import auth_headers, login


async def test_alert_lifecycle_is_scoped_and_audited(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    alert = Alert(
        organization_id=seeded["org_a"].id,
        team_id=seeded["team_a"].id,
        farm_id=seeded["farm_a"].id,
        poultry_house_id=seeded["house_a"].id,
        flock_id=seeded["flock_a"].id,
        severity="CRITICAL",
        category="SANITARY",
        title="Critical demo alert",
        description="Fictitious alert for lifecycle testing.",
        deduplication_key="api-alert-lifecycle",
        requires_acknowledgement=True,
    )
    session.add(alert)
    await session.commit()

    technician_token = await login(client, "technician-a@example.com")
    acknowledge = await client.post(
        f"/api/v1/alerts/{alert.id}/acknowledge",
        headers=auth_headers(technician_token),
        json={"reason": "Reviewed by the assigned technician."},
    )
    assert acknowledge.status_code == 200, acknowledge.text
    assert acknowledge.json()["status"] == "ACKNOWLEDGED"

    manager_token = await login(client, "manager-a@example.com")
    resolve = await client.post(
        f"/api/v1/alerts/{alert.id}/resolve",
        headers=auth_headers(manager_token),
        json={"reason": "Internal follow-up completed."},
    )
    assert resolve.status_code == 200, resolve.text
    assert resolve.json()["status"] == "RESOLVED"

    events = list(
        (
            await session.scalars(
                select(AlertEvent)
                .where(AlertEvent.alert_id == alert.id)
                .order_by(AlertEvent.created_at)
            )
        ).all()
    )
    assert [event.event_type for event in events] == ["ACKNOWLEDGED", "RESOLVED"]

    other_org_token = await login(client, "admin-b@example.com")
    hidden = await client.get(f"/api/v1/alerts/{alert.id}", headers=auth_headers(other_org_token))
    assert hidden.status_code == 404


async def test_rule_creation_and_versioning(
    client: AsyncClient,
    seeded: dict[str, object],
    session: AsyncSession,
) -> None:
    token = await login(client, "admin-a@example.com")
    headers = auth_headers(token)
    create = await client.post(
        "/api/v1/rules",
        headers=headers,
        json={
            "code": "TEST_FEED_STOCK_RULE",
            "name": "Test feed stock rule",
            "description": "Fictitious configurable threshold used by an API test.",
            "category": "FEED",
            "metric": "feed_stock_kg",
            "operator": "<=",
            "threshold": "500",
            "threshold_unit": "kg",
            "time_window": "CURRENT",
            "comparison_period": None,
            "severity": "HIGH",
            "target_roles": ["TECHNICIAN", "MANAGER"],
            "jurisdiction": None,
            "source_reference": "Fictitious test parameter.",
            "effective_from": "2026-07-08",
            "effective_to": None,
            "enabled": True,
            "regulatory_flag": False,
            "parameters": {"demo": True},
        },
    )
    assert create.status_code == 201, create.text
    first = create.json()
    assert first["rule_version"] == 1
    assert Decimal(first["threshold"]) == Decimal("500")

    version = await client.post(
        f"/api/v1/rules/{first['id']}/versions",
        headers=headers,
        json={
            "threshold": "450",
            "effective_from": "2026-08-01",
            "enabled": True,
        },
    )
    assert version.status_code == 201, version.text
    second = version.json()
    assert second["rule_version"] == 2
    assert Decimal(second["threshold"]) == Decimal("450")

    stored = list(
        (
            await session.scalars(
                select(AlertRule)
                .where(
                    AlertRule.organization_id == seeded["org_a"].id,
                    AlertRule.code == "TEST_FEED_STOCK_RULE",
                )
                .order_by(AlertRule.rule_version)
            )
        ).all()
    )
    assert len(stored) == 2
    assert stored[0].enabled is False
    assert stored[1].enabled is True
