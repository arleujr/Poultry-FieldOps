import re
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import (
    Alert,
    DailyRecord,
    Farm,
    FeedDemandForecast,
    FeedInventory,
    Flock,
    Occurrence,
    PoultryHouse,
)


@dataclass(frozen=True, slots=True)
class AssistantIntent:
    intent: str
    parameters: dict[str, object]
    confidence: float


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.lower())
    return "".join(char for char in text if not unicodedata.combining(char))


def extract_intent(message: str, today: date) -> AssistantIntent:
    text = normalize(message)
    if "o que aconteceu hoje" in text or "resumo de hoje" in text:
        return AssistantIntent("get_daily_summary", {"date": today.isoformat()}, 0.97)
    if "nao preencheram" in text or re.search(r"registros (?:ainda )?(?:estao )?pendentes", text):
        return AssistantIntent("list_missing_daily_records", {"date": today.isoformat()}, 0.96)
    if "alertas criticos" in text:
        return AssistantIntent("list_critical_alerts", {}, 0.98)
    if "alertas" in text:
        return AssistantIntent("list_open_alerts", {}, 0.9)
    if "ocorrencias abertas" in text or "ocorrencias sem resposta" in text:
        return AssistantIntent("list_open_occurrences", {}, 0.95)
    if "pedidos de ajuda" in text and "sem resposta" in text:
        return AssistantIntent("get_unanswered_help_requests", {}, 0.96)
    if "pouca racao" in text or "estoque" in text and "racao" in text:
        return AssistantIntent("get_feed_stock_status", {}, 0.9)
    if "demanda" in text and "racao" in text or "racao sera necessario" in text:
        days = 3 if "tres" in text or "3" in text else 1
        return AssistantIntent("get_feed_demand_forecast", {"days": days}, 0.92)
    if "mortalidade" in text and "ontem" in text:
        return AssistantIntent(
            "get_mortality_summary", {"date": (today - timedelta(days=1)).isoformat()}, 0.94
        )
    if "registro de hoje" in text and ("enviado" in text or "feito" in text):
        return AssistantIntent("get_daily_record_status", {"date": today.isoformat()}, 0.95)
    farm_match = re.search(r"como esta (?:a )?(.+)$", text)
    if farm_match:
        return AssistantIntent("get_farm_status", {"farm_name": farm_match.group(1).strip()}, 0.88)
    if "quero registrar" in text:
        return AssistantIntent("start_daily_record", {}, 0.9)
    if "preciso de ajuda" in text:
        return AssistantIntent("start_occurrence_report", {}, 0.95)
    return AssistantIntent("unknown", {}, 0.2)


def scoped_farms_query(context: AuthContext) -> Select[tuple[Farm]]:
    query = select(Farm).where(
        Farm.organization_id == context.organization_id, Farm.active.is_(True)
    )
    if context.has_any_role("ADMIN"):
        return query
    if context.has_any_role("MANAGER") and context.team_id is not None:
        return query.where(Farm.team_id == context.team_id)
    return query.where(Farm.id.in_(context.farm_ids))


async def execute_intent(
    session: AsyncSession,
    context: AuthContext,
    extracted: AssistantIntent,
) -> tuple[str, dict[str, object]]:
    handler = HANDLERS.get(extracted.intent)
    if handler is None:
        return (
            "Não foi possível identificar a consulta. Tente perguntar sobre registros pendentes, alertas, ocorrências ou estoque de ração.",
            {},
        )
    return await handler(session, context, extracted.parameters)


async def daily_summary(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    target_date = date.fromisoformat(str(parameters["date"]))
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    flock_ids = list(
        (
            await session.scalars(
                select(Flock.id)
                .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
                .where(
                    Flock.organization_id == context.organization_id,
                    Flock.status == "ACTIVE",
                    PoultryHouse.farm_id.in_(farm_ids),
                )
            )
        ).all()
    )
    received = int(
        await session.scalar(
            select(func.count(DailyRecord.id)).where(
                DailyRecord.organization_id == context.organization_id,
                DailyRecord.flock_id.in_(flock_ids),
                DailyRecord.record_date == target_date,
                DailyRecord.confirmation_status == "CONFIRMED",
            )
        )
        or 0
    )
    open_alerts = int(
        await session.scalar(
            select(func.count(Alert.id)).where(
                Alert.organization_id == context.organization_id,
                Alert.farm_id.in_(farm_ids),
                Alert.status == "OPEN",
            )
        )
        or 0
    )
    open_occurrences = int(
        await session.scalar(
            select(func.count(Occurrence.id)).where(
                Occurrence.organization_id == context.organization_id,
                Occurrence.farm_id.in_(farm_ids),
                Occurrence.status.not_in(["RESOLVED", "CLOSED"]),
            )
        )
        or 0
    )
    pending = max(0, len(flock_ids) - received)
    data: dict[str, object] = {
        "active_flocks": len(flock_ids),
        "received_records": received,
        "pending_records": pending,
        "open_alerts": open_alerts,
        "open_occurrences": open_occurrences,
    }
    text = (
        f"Resumo de {target_date.strftime('%d/%m/%Y')}: {received} de {len(flock_ids)} lotes enviaram "
        f"registro; {pending} estão pendentes; há {open_alerts} alertas e {open_occurrences} ocorrências abertas."
    )
    return text, data


async def missing_daily_records(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    target_date = date.fromisoformat(str(parameters["date"]))
    farms = list((await session.scalars(scoped_farms_query(context))).all())
    rows = (
        await session.execute(
            select(Flock, PoultryHouse, Farm)
            .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
            .join(Farm, Farm.id == PoultryHouse.farm_id)
            .where(Flock.status == "ACTIVE", Farm.id.in_([farm.id for farm in farms]))
        )
    ).all()
    existing = set(
        (
            await session.scalars(
                select(DailyRecord.flock_id).where(
                    DailyRecord.organization_id == context.organization_id,
                    DailyRecord.record_date == target_date,
                    DailyRecord.confirmation_status == "CONFIRMED",
                )
            )
        ).all()
    )
    missing = [
        {"flock_id": str(flock.id), "flock": flock.code, "house": house.name, "farm": farm.name}
        for flock, house, farm in rows
        if flock.id not in existing
    ]
    text = (
        "Todos os lotes enviaram o registro."
        if not missing
        else f"Há {len(missing)} registros pendentes."
    )
    return text, {"items": missing, "date": target_date.isoformat()}


async def open_alerts(
    session: AsyncSession,
    context: AuthContext,
    parameters: dict[str, object],
    critical: bool = False,
) -> tuple[str, dict[str, object]]:
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    query = select(Alert).where(
        Alert.organization_id == context.organization_id,
        Alert.farm_id.in_(farm_ids),
        Alert.status == "OPEN",
    )
    if critical:
        query = query.where(Alert.severity == "CRITICAL")
    rows = list((await session.scalars(query.order_by(Alert.created_at.desc()).limit(20))).all())
    label = "críticos" if critical else "abertos"
    return f"Foram encontrados {len(rows)} alertas {label}.", {
        "items": [
            {
                "id": str(row.id),
                "title": row.title,
                "severity": row.severity,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


async def critical_alerts(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    return await open_alerts(session, context, parameters, critical=True)


async def open_occurrences(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    rows = list(
        (
            await session.scalars(
                select(Occurrence).where(
                    Occurrence.organization_id == context.organization_id,
                    Occurrence.farm_id.in_(farm_ids),
                    Occurrence.status.not_in(["RESOLVED", "CLOSED"]),
                )
            )
        ).all()
    )
    return f"Há {len(rows)} ocorrências abertas.", {
        "items": [
            {
                "id": str(row.id),
                "category": row.category,
                "status": row.status,
                "urgency": row.perceived_urgency,
            }
            for row in rows
        ]
    }


async def unanswered_help_requests(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    rows = list(
        (
            await session.scalars(
                select(Occurrence).where(
                    Occurrence.organization_id == context.organization_id,
                    Occurrence.farm_id.in_(farm_ids),
                    Occurrence.status == "AWAITING_TECHNICIAN",
                )
            )
        ).all()
    )
    return f"Há {len(rows)} pedidos de ajuda aguardando resposta.", {"count": len(rows)}


async def feed_stock_status(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    inventories = list(
        (
            await session.scalars(
                select(FeedInventory).where(
                    FeedInventory.organization_id == context.organization_id,
                    FeedInventory.farm_id.in_(farm_ids),
                )
            )
        ).all()
    )
    low = [item for item in inventories if item.available_stock_kg <= item.safety_stock_kg]
    return f"{len(low)} estoques estão no nível de segurança ou abaixo.", {
        "items": [
            {
                "farm_id": str(item.farm_id),
                "feed_type_id": str(item.feed_type_id),
                "available_stock_kg": str(item.available_stock_kg),
                "safety_stock_kg": str(item.safety_stock_kg),
            }
            for item in low
        ]
    }


async def feed_demand_forecast(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    latest_date = await session.scalar(
        select(func.max(FeedDemandForecast.calculated_at)).where(
            FeedDemandForecast.organization_id == context.organization_id,
            FeedDemandForecast.farm_id.in_(farm_ids),
        )
    )
    if latest_date is None:
        return "Ainda não há projeções calculadas.", {"total_requirement_kg": None}
    rows = list(
        (
            await session.scalars(
                select(FeedDemandForecast).where(
                    FeedDemandForecast.organization_id == context.organization_id,
                    FeedDemandForecast.farm_id.in_(farm_ids),
                    FeedDemandForecast.calculated_at == latest_date,
                )
            )
        ).all()
    )
    total = sum((Decimal(row.projected_requirement_kg) for row in rows), Decimal(0))
    return f"A demanda projetada nos cálculos mais recentes é de {total} kg.", {
        "total_requirement_kg": str(total),
        "calculated_at": latest_date.isoformat(),
    }


async def mortality_summary(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    target_date = date.fromisoformat(str(parameters["date"]))
    farm_ids = list(
        (await session.scalars(scoped_farms_query(context).with_only_columns(Farm.id))).all()
    )
    total = await session.scalar(
        select(func.sum(DailyRecord.mortality_count))
        .join(Flock, Flock.id == DailyRecord.flock_id)
        .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
        .where(
            DailyRecord.organization_id == context.organization_id,
            PoultryHouse.farm_id.in_(farm_ids),
            DailyRecord.record_date == target_date,
            DailyRecord.confirmation_status == "CONFIRMED",
        )
    )
    if total is None:
        return "Não há mortalidade registrada para a data consultada.", {"mortality_count": None}
    return f"A mortalidade registrada foi de {int(total)} aves.", {"mortality_count": int(total)}


async def daily_record_status(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    target_date = date.fromisoformat(str(parameters["date"]))
    count = int(
        await session.scalar(
            select(func.count(DailyRecord.id)).where(
                DailyRecord.organization_id == context.organization_id,
                DailyRecord.created_by == context.user_id,
                DailyRecord.record_date == target_date,
                DailyRecord.confirmation_status == "CONFIRMED",
            )
        )
        or 0
    )
    return (
        ("O registro de hoje foi confirmado." if count else "Não há registro confirmado hoje."),
        {"confirmed": count > 0, "date": target_date.isoformat()},
    )


async def farm_status(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    farm_name = str(parameters.get("farm_name", ""))
    farm = await session.scalar(
        scoped_farms_query(context).where(func.lower(Farm.name).contains(farm_name.lower()))
    )
    if farm is None:
        return "Granja não encontrada no escopo autorizado.", {}
    active_flocks = int(
        await session.scalar(
            select(func.count(Flock.id))
            .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
            .where(PoultryHouse.farm_id == farm.id, Flock.status == "ACTIVE")
        )
        or 0
    )
    open_alert_count = int(
        await session.scalar(
            select(func.count(Alert.id)).where(Alert.farm_id == farm.id, Alert.status == "OPEN")
        )
        or 0
    )
    return (
        f"{farm.name} possui {active_flocks} lotes ativos e {open_alert_count} alertas abertos.",
        {
            "farm_id": str(farm.id),
            "active_flocks": active_flocks,
            "open_alerts": open_alert_count,
        },
    )


async def start_daily_record(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    return "O registro diário pode ser iniciado pelo formulário guiado.", {
        "action_url": "/daily-record/new"
    }


async def start_occurrence(
    session: AsyncSession, context: AuthContext, parameters: dict[str, object]
) -> tuple[str, dict[str, object]]:
    return "O pedido de ajuda pode ser iniciado pelo formulário de ocorrência.", {
        "action_url": "/occurrences/new"
    }


Handler = Callable[
    [AsyncSession, AuthContext, dict[str, object]],
    Awaitable[tuple[str, dict[str, object]]],
]

HANDLERS: dict[str, Handler] = {
    "get_daily_summary": daily_summary,
    "list_missing_daily_records": missing_daily_records,
    "list_open_alerts": open_alerts,
    "list_critical_alerts": critical_alerts,
    "list_open_occurrences": open_occurrences,
    "get_unanswered_help_requests": unanswered_help_requests,
    "get_feed_stock_status": feed_stock_status,
    "get_feed_demand_forecast": feed_demand_forecast,
    "get_mortality_summary": mortality_summary,
    "get_daily_record_status": daily_record_status,
    "get_farm_status": farm_status,
    "start_daily_record": start_daily_record,
    "start_occurrence_report": start_occurrence,
}
