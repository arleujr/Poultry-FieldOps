from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.models import (
    DailyRecord,
    FeedDelivery,
    FeedStockSnapshot,
    FeedType,
    Flock,
    FlockWithdrawal,
    ScheduledActivity,
    WeightMeasurement,
)


class FlockMetrics(TypedDict):
    bird_age_days: int
    transport_mortality: int
    cumulative_mortality: int
    cumulative_culls: int
    cumulative_losses: int
    withdrawn_birds: int
    estimated_live_birds: int
    mortality_percentage: str | None
    latest_weight_g: str | None
    latest_weight_date: date | None
    accumulated_gpd_g_day: str | None
    interval_gpd_g_day: str | None
    feed_delivered_kg: str | None
    feed_stock_kg: str | None
    feed_stock_measured_at: datetime | None
    feed_stock_data_quality: str | None
    feed_stock_level_index: int | None
    feed_stock_fill_percentage: str | None
    current_feed_type: str | None
    estimated_feed_consumed_kg: str | None
    apparent_feed_conversion: str | None
    estimated_feed_days_remaining: str | None
    projected_feed_depletion_date: date | None
    pending_activities: int
    overdue_activities: int
    last_record_date: date | None


def decimal_string(value: Decimal | None, places: str = "0.01") -> str | None:
    if value is None:
        return None
    return str(value.quantize(Decimal(places), rounding=ROUND_HALF_UP))


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


async def _feed_duration_estimate(
    session: AsyncSession,
    flock_id: uuid.UUID,
    latest_stock: FeedStockSnapshot | None,
) -> tuple[Decimal | None, date | None]:
    if latest_stock is None:
        return None, None
    previous_stock = await session.scalar(
        select(FeedStockSnapshot)
        .where(
            FeedStockSnapshot.flock_id == flock_id,
            FeedStockSnapshot.measured_at < latest_stock.measured_at,
        )
        .order_by(FeedStockSnapshot.measured_at.desc())
        .limit(1)
    )
    if previous_stock is None:
        return None, None
    latest_measured_at = _as_utc(latest_stock.measured_at)
    previous_measured_at = _as_utc(previous_stock.measured_at)
    elapsed_days = Decimal(str((latest_measured_at - previous_measured_at).total_seconds() / 86400))
    if elapsed_days < Decimal("0.5"):
        return None, None
    delivered_between = Decimal(
        await session.scalar(
            select(func.coalesce(func.sum(FeedDelivery.quantity_kg), 0)).where(
                FeedDelivery.flock_id == flock_id,
                FeedDelivery.status == "DELIVERED",
                FeedDelivery.delivered_at > previous_stock.measured_at,
                FeedDelivery.delivered_at <= latest_stock.measured_at,
            )
        )
        or 0
    )
    consumed = previous_stock.quantity_kg + delivered_between - latest_stock.quantity_kg
    if consumed <= 0:
        return None, None
    daily_consumption = consumed / elapsed_days
    if daily_consumption <= 0:
        return None, None
    days_remaining = latest_stock.quantity_kg / daily_consumption
    depletion = latest_stock.measured_at.date() + timedelta(days=max(0, int(days_remaining)))
    return days_remaining, depletion


async def calculate_flock_metrics(
    session: AsyncSession,
    flock: Flock,
    *,
    reference_date: date | None = None,
) -> FlockMetrics:
    today = reference_date or date.today()
    bird_age_days = max(0, (today - flock.placed_at).days)

    mortality_total, cull_total = (
        await session.execute(
            select(
                func.coalesce(func.sum(DailyRecord.mortality_count), 0),
                func.coalesce(func.sum(DailyRecord.cull_count), 0),
            ).where(
                DailyRecord.flock_id == flock.id,
                DailyRecord.confirmation_status == "CONFIRMED",
            )
        )
    ).one()
    mortality_total_int = int(mortality_total or 0)
    cull_total_int = int(cull_total or 0)
    withdrawn_total = int(
        await session.scalar(
            select(func.coalesce(func.sum(FlockWithdrawal.bird_count), 0)).where(
                FlockWithdrawal.flock_id == flock.id
            )
        )
        or 0
    )
    estimated_live_birds = max(
        0,
        flock.initial_bird_count - mortality_total_int - cull_total_int - withdrawn_total,
    )
    mortality_percentage = (
        Decimal(mortality_total_int) * Decimal(100) / Decimal(flock.initial_bird_count)
        if flock.initial_bird_count
        else None
    )

    weights = list(
        (
            await session.scalars(
                select(WeightMeasurement)
                .where(
                    WeightMeasurement.flock_id == flock.id,
                    WeightMeasurement.confirmation_status == "CONFIRMED",
                )
                .order_by(
                    WeightMeasurement.measurement_date.desc(),
                    WeightMeasurement.measured_at.desc(),
                )
                .limit(2)
            )
        ).all()
    )
    latest_weight = weights[0] if weights else None
    previous_weight = weights[1] if len(weights) > 1 else None
    accumulated_gpd: Decimal | None = None
    interval_gpd: Decimal | None = None
    if latest_weight is not None:
        latest_age = latest_weight.bird_age_days
        if latest_age is None and latest_weight.measurement_date is not None:
            latest_age = max(0, (latest_weight.measurement_date - flock.placed_at).days)
        if latest_age and flock.initial_average_weight_g is not None:
            accumulated_gpd = (
                latest_weight.average_weight_g - flock.initial_average_weight_g
            ) / Decimal(latest_age)
        if previous_weight is not None:
            latest_date = latest_weight.measurement_date or latest_weight.measured_at.date()
            previous_date = previous_weight.measurement_date or previous_weight.measured_at.date()
            interval_days = (latest_date - previous_date).days
            if interval_days > 0:
                interval_gpd = (
                    latest_weight.average_weight_g - previous_weight.average_weight_g
                ) / Decimal(interval_days)

    total_delivered = await session.scalar(
        select(func.coalesce(func.sum(FeedDelivery.quantity_kg), 0)).where(
            FeedDelivery.flock_id == flock.id,
            FeedDelivery.status == "DELIVERED",
        )
    )
    latest_stock_row = (
        await session.execute(
            select(FeedStockSnapshot, FeedType)
            .join(FeedType, FeedType.id == FeedStockSnapshot.feed_type_id)
            .where(FeedStockSnapshot.flock_id == flock.id)
            .order_by(FeedStockSnapshot.measured_at.desc())
            .limit(1)
        )
    ).one_or_none()
    latest_stock = latest_stock_row[0] if latest_stock_row else None
    latest_feed_type = latest_stock_row[1] if latest_stock_row else None
    delivered_decimal = Decimal(total_delivered or 0)
    initial_stock = Decimal(flock.initial_feed_stock_kg or 0)
    consumed_feed: Decimal | None = None
    feed_conversion: Decimal | None = None
    feed_data_quality: str | None = None
    if latest_stock is not None:
        consumed_feed = max(
            Decimal(0), initial_stock + delivered_decimal - latest_stock.quantity_kg
        )
        feed_data_quality = latest_stock.data_quality
        if latest_weight is not None and estimated_live_birds > 0:
            biomass_kg = (
                Decimal(estimated_live_birds) * latest_weight.average_weight_g / Decimal(1000)
            )
            if biomass_kg > 0:
                feed_conversion = consumed_feed / biomass_kg
    days_remaining, depletion_date = await _feed_duration_estimate(session, flock.id, latest_stock)

    pending_activities = int(
        await session.scalar(
            select(func.count(ScheduledActivity.id)).where(
                ScheduledActivity.flock_id == flock.id,
                ScheduledActivity.status.in_(["PENDING", "IN_PROGRESS"]),
            )
        )
        or 0
    )
    overdue_activities = int(
        await session.scalar(
            select(func.count(ScheduledActivity.id)).where(
                ScheduledActivity.flock_id == flock.id,
                ScheduledActivity.status.in_(["PENDING", "IN_PROGRESS"]),
                ScheduledActivity.due_at < func.now(),
            )
        )
        or 0
    )

    last_record_date_value = await session.scalar(
        select(func.max(DailyRecord.record_date)).where(
            DailyRecord.flock_id == flock.id,
            DailyRecord.confirmation_status == "CONFIRMED",
        )
    )
    return {
        "bird_age_days": bird_age_days,
        "transport_mortality": int(flock.transport_mortality or 0),
        "cumulative_mortality": mortality_total_int,
        "cumulative_culls": cull_total_int,
        "cumulative_losses": mortality_total_int + cull_total_int,
        "withdrawn_birds": withdrawn_total,
        "estimated_live_birds": estimated_live_birds,
        "mortality_percentage": decimal_string(mortality_percentage, "0.01"),
        "latest_weight_g": decimal_string(
            latest_weight.average_weight_g if latest_weight else None, "0.01"
        ),
        "latest_weight_date": (
            latest_weight.measurement_date or latest_weight.measured_at.date()
            if latest_weight
            else None
        ),
        "accumulated_gpd_g_day": decimal_string(accumulated_gpd, "0.01"),
        "interval_gpd_g_day": decimal_string(interval_gpd, "0.01"),
        "feed_delivered_kg": decimal_string(delivered_decimal, "0.001"),
        "feed_stock_kg": decimal_string(
            latest_stock.quantity_kg if latest_stock else None, "0.001"
        ),
        "feed_stock_measured_at": latest_stock.measured_at if latest_stock else None,
        "feed_stock_data_quality": feed_data_quality,
        "feed_stock_level_index": latest_stock.level_index if latest_stock else None,
        "feed_stock_fill_percentage": decimal_string(
            latest_stock.fill_percentage if latest_stock else None, "0.01"
        ),
        "current_feed_type": latest_feed_type.name if latest_feed_type else None,
        "estimated_feed_consumed_kg": decimal_string(consumed_feed, "0.001"),
        "apparent_feed_conversion": decimal_string(feed_conversion, "0.01"),
        "estimated_feed_days_remaining": decimal_string(days_remaining, "0.1"),
        "projected_feed_depletion_date": depletion_date,
        "pending_activities": pending_activities,
        "overdue_activities": overdue_activities,
        "last_record_date": last_record_date_value
        if isinstance(last_record_date_value, date)
        else None,
    }


async def latest_daily_mortality(
    session: AsyncSession,
    flock_id: uuid.UUID,
) -> tuple[int | None, Decimal | None]:
    recent = list(
        (
            await session.execute(
                select(DailyRecord.record_date, DailyRecord.mortality_count)
                .where(
                    DailyRecord.flock_id == flock_id,
                    DailyRecord.confirmation_status == "CONFIRMED",
                    DailyRecord.mortality_count.is_not(None),
                )
                .order_by(DailyRecord.record_date.desc())
                .limit(4)
            )
        ).all()
    )
    if not recent:
        return None, None
    latest = int(recent[0][1] or 0)
    historical = [Decimal(int(row[1] or 0)) for row in recent[1:]]
    average = sum(historical, Decimal(0)) / Decimal(len(historical)) if historical else None
    return latest, average
