from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select

from poultry_fieldops.database import SessionLocal
from poultry_fieldops.field_operations.service import create_flock_schedule
from poultry_fieldops.models import (
    DailyRecord,
    Farm,
    FeedDelivery,
    FeedDeliveryStatusHistory,
    FeedRequest,
    FeedRequestStatusHistory,
    FeedStockSnapshot,
    FeedType,
    Flock,
    Necropsy,
    NecropsyFinding,
    Occurrence,
    Organization,
    PoultryHouse,
    Role,
    ScheduledActivity,
    Silo,
    SwabCollection,
    Team,
    TechnicalDiaryEntry,
    TechnicianFarmAssignment,
    User,
    UserFarmAssignment,
    UserRole,
    WeightMeasurement,
)
from poultry_fieldops.security import hash_password

DEMO_PASSWORD = "FieldOpsDemo!2026"

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "ADMIN": ["*"],
    "MANAGER": ["team:read", "farm:read", "analytics:read", "task:manage"],
    "TECHNICIAN": [
        "assigned_farm:read",
        "flock:manage",
        "daily_record:review",
        "occurrence:manage",
        "visit:manage",
        "feed_request:review",
    ],
    "FARM_WORKER": [
        "assigned_farm:read",
        "daily_record:create",
        "weight:create",
        "feed_stock:create",
        "feed_request:create",
        "occurrence:create",
    ],
}

FARM_NAMES = [
    "Granja Boa Esperança",
    "Granja Horizonte",
    "Granja Santa Clara",
    "Granja São Bento",
    "Granja Paraíso",
    "Granja Recanto Verde",
    "Granja Vale do Sol",
    "Granja Campo Novo",
]

GENETIC_LINES = ["Cobb 500", "Ross 308", "Cobb 500", "Ross 308"]


async def seed() -> None:
    async with SessionLocal() as session:
        existing = await session.scalar(
            select(Organization).where(Organization.slug == "integracao-avicola-demo")
        )
        if existing is not None:
            print("Demo data already exists.")
            return

        organization = Organization(
            name="Integração Avícola Demo",
            slug="integracao-avicola-demo",
            settings={
                "feed_low_stock_threshold_kg": 1800,
                "broiler_schedule_templates": {
                    "BROILER_STANDARD_V1": [
                        {
                            "activity_type": "WEIGHING",
                            "title": "Pesagem de 7 dias",
                            "age_days": 7,
                            "owner": "FARM_WORKER",
                        },
                        {
                            "activity_type": "NECROPSY",
                            "title": "Necropsia de acompanhamento",
                            "age_days": 7,
                            "owner": "TECHNICIAN",
                        },
                        {
                            "activity_type": "WEIGHING",
                            "title": "Pesagem de 14 dias",
                            "age_days": 14,
                            "owner": "FARM_WORKER",
                        },
                        {
                            "activity_type": "WEIGHING",
                            "title": "Pesagem de 21 dias",
                            "age_days": 21,
                            "owner": "FARM_WORKER",
                        },
                        {
                            "activity_type": "SWAB",
                            "title": "Coleta de swab",
                            "age_days": 21,
                            "owner": "TECHNICIAN",
                        },
                        {
                            "activity_type": "WEIGHING",
                            "title": "Pesagem de 28 dias",
                            "age_days": 28,
                            "owner": "FARM_WORKER",
                        },
                        {
                            "activity_type": "WEIGHING",
                            "title": "Pesagem de 35 dias",
                            "age_days": 35,
                            "owner": "FARM_WORKER",
                        },
                        {
                            "activity_type": "WITHDRAWAL_PREPARATION",
                            "title": "Preparar retirada do lote",
                            "age_days": 40,
                            "owner": "TECHNICIAN",
                        },
                    ]
                },
            },
        )
        session.add(organization)
        await session.flush()
        team = Team(organization_id=organization.id, name="Equipe Regional Centro")
        session.add(team)
        await session.flush()

        roles: dict[str, Role] = {}
        for code, permissions in ROLE_PERMISSIONS.items():
            role = Role(code=code, name=code.replace("_", " ").title(), permissions=permissions)
            session.add(role)
            roles[code] = role
        await session.flush()

        accounts = [
            ("Administrador Demo", "admin@example.com", "+5511999990001", "ADMIN"),
            ("Gerente Regional Demo", "manager@example.com", "+5511999990002", "MANAGER"),
            ("Técnico João Demo", "technician@example.com", "+5511999990003", "TECHNICIAN"),
            ("Técnica Maria Demo", "technician2@example.com", "+5511999990007", "TECHNICIAN"),
            ("Técnico Carlos Demo", "technician3@example.com", "+5511999990008", "TECHNICIAN"),
        ]
        users_by_email: dict[str, User] = {}
        for full_name, email, phone, _role_code in accounts:
            user = User(
                organization_id=organization.id,
                team_id=team.id,
                full_name=full_name,
                email=email,
                phone=phone,
                password_hash=hash_password(DEMO_PASSWORD),
            )
            session.add(user)
            users_by_email[email] = user
        for index in range(len(FARM_NAMES)):
            email = "worker@example.com" if index == 0 else f"worker{index + 1}@example.com"
            worker = User(
                organization_id=organization.id,
                team_id=team.id,
                full_name=f"Granjeiro Demo {index + 1}",
                email=email,
                phone=f"+551199998{index + 1:04d}",
                password_hash=hash_password(DEMO_PASSWORD),
            )
            session.add(worker)
            users_by_email[email] = worker
        await session.flush()

        account_roles = {
            "admin@example.com": "ADMIN",
            "manager@example.com": "MANAGER",
            "technician@example.com": "TECHNICIAN",
            "technician2@example.com": "TECHNICIAN",
            "technician3@example.com": "TECHNICIAN",
        }
        for email in users_by_email:
            if email.startswith("worker"):
                account_roles[email] = "FARM_WORKER"
        for email, role_code in account_roles.items():
            session.add(
                UserRole(
                    organization_id=organization.id,
                    user_id=users_by_email[email].id,
                    role_id=roles[role_code].id,
                )
            )

        feed_types = [
            FeedType(
                organization_id=organization.id,
                name="Pré-inicial",
                code="PRE_STARTER",
                created_by=users_by_email["admin@example.com"].id,
            ),
            FeedType(
                organization_id=organization.id,
                name="Inicial",
                code="STARTER",
                created_by=users_by_email["admin@example.com"].id,
            ),
            FeedType(
                organization_id=organization.id,
                name="Crescimento",
                code="GROWER",
                created_by=users_by_email["admin@example.com"].id,
            ),
            FeedType(
                organization_id=organization.id,
                name="Engorda",
                code="FINISHER",
                created_by=users_by_email["admin@example.com"].id,
            ),
            FeedType(
                organization_id=organization.id,
                name="Abate",
                code="WITHDRAWAL",
                created_by=users_by_email["admin@example.com"].id,
            ),
        ]
        session.add_all(feed_types)
        await session.flush()

        today = date.today()
        technicians = [
            users_by_email["technician@example.com"],
            users_by_email["technician2@example.com"],
            users_by_email["technician3@example.com"],
        ]
        created_flocks: list[Flock] = []
        created_farms: list[Farm] = []

        for index, farm_name in enumerate(FARM_NAMES):
            technician = (
                technicians[0] if index < 4 else technicians[1] if index < 7 else technicians[2]
            )
            worker_email = "worker@example.com" if index == 0 else f"worker{index + 1}@example.com"
            worker = users_by_email[worker_email]
            farm = Farm(
                organization_id=organization.id,
                team_id=team.id,
                name=farm_name,
                city="Município Demo",
                state="MG",
                created_by=users_by_email["admin@example.com"].id,
            )
            session.add(farm)
            await session.flush()
            created_farms.append(farm)
            house = PoultryHouse(
                organization_id=organization.id,
                farm_id=farm.id,
                name="Aviário 1",
                capacity=32000,
                created_by=users_by_email["admin@example.com"].id,
            )
            session.add(house)
            await session.flush()
            age_days = [24, 10, 34, 18, 7, 29, 15, 40][index]
            initial_count = 30000 + index * 250
            flock = Flock(
                organization_id=organization.id,
                poultry_house_id=house.id,
                code=f"{today.year}-{index + 1:03d}",
                production_type="BROILER",
                sex=["MIXED", "MALE", "FEMALE"][index % 3],
                genetic_line=GENETIC_LINES[index % len(GENETIC_LINES)],
                placed_at=today - timedelta(days=age_days),
                placement_time=time(hour=6, minute=30),
                hatch_date=today - timedelta(days=age_days),
                expected_withdrawal_date=today - timedelta(days=age_days) + timedelta(days=42),
                initial_bird_count=initial_count,
                received_bird_count=initial_count + 15,
                initial_average_weight_g=Decimal("43.5") + Decimal(index) / Decimal(10),
                initial_feed_stock_kg=Decimal("500"),
                breeder_farm=f"Matrizeiro Demo {index % 3 + 1}",
                breeder_flock=f"M-{today.year}-{100 + index}",
                hatchery="Incubatório Regional Demo",
                source_location="Unidade de origem demonstrativa",
                transport_reference=f"TR-{today.year}-{index + 1:03d}",
                driver_name="Motorista Demo",
                vehicle_description="Caminhão climatizado",
                vehicle_plate=f"DEM{index + 1}A00",
                transport_mortality=15,
                litter_type="Maravalha",
                litter_condition="Nova",
                schedule_template_code="BROILER_STANDARD_V1",
                calculation_profile_code="ESTIMATED_FCR_V1",
                notes="Lote acompanhado no ambiente de demonstração.",
                status="ACTIVE",
                created_by=technician.id,
            )
            session.add(flock)
            await session.flush()
            created_flocks.append(flock)

            session.add_all(
                [
                    UserFarmAssignment(
                        organization_id=organization.id,
                        user_id=technician.id,
                        farm_id=farm.id,
                        scope="READ_WRITE",
                    ),
                    UserFarmAssignment(
                        organization_id=organization.id,
                        user_id=worker.id,
                        farm_id=farm.id,
                        scope="READ_WRITE",
                    ),
                    TechnicianFarmAssignment(
                        organization_id=organization.id,
                        technician_id=technician.id,
                        farm_id=farm.id,
                    ),
                ]
            )

            await create_flock_schedule(
                session,
                flock=flock,
                team_id=team.id,
                farm_id=farm.id,
                assigned_technician_id=technician.id,
                assigned_farm_worker_id=worker.id,
                created_by=technician.id,
            )

            silo = Silo(
                organization_id=organization.id,
                farm_id=farm.id,
                poultry_house_id=house.id,
                name="Silo principal",
                capacity_kg=Decimal("12000"),
                layer_count=8,
                created_by=technician.id,
            )
            session.add(silo)
            await session.flush()

            relevant_feed = feed_types[min(age_days // 9, len(feed_types) - 1)]
            delivered_total = Decimal("6500") + Decimal(index * 250)
            current_stock = (
                Decimal("900") if index in {1, 4} else Decimal("2600") + Decimal(index * 100)
            )
            historical_delivery = FeedDelivery(
                organization_id=organization.id,
                farm_id=farm.id,
                flock_id=flock.id,
                silo_id=silo.id,
                feed_type_id=relevant_feed.id,
                quantity_kg=delivered_total,
                scheduled_for=datetime.now(UTC) - timedelta(days=2),
                delivered_at=datetime.now(UTC) - timedelta(days=2),
                status="DELIVERED",
                document_reference=f"NF-DEMO-{index + 1:03d}",
                received_by=worker.id,
                created_by=worker.id,
            )
            session.add(historical_delivery)
            await session.flush()
            session.add(
                FeedDeliveryStatusHistory(
                    organization_id=organization.id,
                    delivery_id=historical_delivery.id,
                    previous_status=None,
                    new_status="DELIVERED",
                    note="Entrega concluída conforme programação.",
                    created_by=worker.id,
                )
            )
            session.add(
                FeedStockSnapshot(
                    organization_id=organization.id,
                    farm_id=farm.id,
                    flock_id=flock.id,
                    silo_id=silo.id,
                    feed_type_id=relevant_feed.id,
                    quantity_kg=current_stock,
                    level_index=max(
                        1,
                        min(
                            8,
                            int(
                                (current_stock / Decimal("12000") * Decimal(8)).to_integral_value()
                            ),
                        ),
                    ),
                    fill_percentage=current_stock * Decimal(100) / Decimal("12000"),
                    measured_at=datetime.now(UTC) - timedelta(hours=index),
                    measurement_method="VISUAL_LAYER",
                    data_quality="ESTIMATED",
                    notes="Estimativa informada pela camada visível do silo.",
                    source="APP",
                    created_by=worker.id,
                )
            )

            cumulative_mortality = 15
            for day_offset in range(6, -1, -1):
                record_date = today - timedelta(days=day_offset)
                if index in {2, 6} and day_offset == 0:
                    mortality = 72 + index
                else:
                    mortality = 5 + index + (6 - day_offset)
                culls = 1 + index % 3
                cumulative_mortality += mortality + culls
                session.add(
                    DailyRecord(
                        organization_id=organization.id,
                        flock_id=flock.id,
                        poultry_house_id=house.id,
                        record_date=record_date,
                        bird_age_days=max(0, (record_date - flock.placed_at).days),
                        mortality_count=mortality,
                        cull_count=culls,
                        estimated_live_birds=initial_count - cumulative_mortality,
                        source="APP",
                        confirmation_status="CONFIRMED",
                        client_generated_id=uuid.uuid4(),
                        idempotency_key=f"seed-{flock.id}-{record_date}",
                        created_by=worker.id,
                        confirmed_by=worker.id,
                        confirmed_at=datetime.now(UTC),
                        data_quality={"demo": True},
                    )
                )

            for weighing_age in [7, 14, 21, 28, 35]:
                if weighing_age > age_days:
                    continue
                avg_weight = (
                    Decimal("43.5") + Decimal(weighing_age) * Decimal("54") + Decimal(index * 8)
                )
                session.add(
                    WeightMeasurement(
                        organization_id=organization.id,
                        flock_id=flock.id,
                        poultry_house_id=house.id,
                        measurement_date=flock.placed_at + timedelta(days=weighing_age),
                        bird_age_days=weighing_age,
                        average_weight_g=avg_weight,
                        minimum_weight_g=avg_weight - Decimal("110"),
                        maximum_weight_g=avg_weight + Decimal("120"),
                        sample_size=100,
                        method="Amostragem manual",
                        notes=None,
                        source="APP",
                        confirmation_status="CONFIRMED",
                        measured_at=datetime.combine(
                            flock.placed_at + timedelta(days=weighing_age),
                            time(hour=8),
                            tzinfo=UTC,
                        ),
                        created_by=worker.id,
                    )
                )

            if index in {0, 2}:
                occurrence = Occurrence(
                    organization_id=organization.id,
                    team_id=team.id,
                    farm_id=farm.id,
                    poultry_house_id=house.id,
                    flock_id=flock.id,
                    category="birds" if index == 2 else "equipment",
                    perceived_urgency="UNCLASSIFIED",
                    status="AWAITING_TECHNICIAN",
                    description=(
                        "As aves estão mais paradas e foi observado aumento das mortes desde ontem."
                        if index == 2
                        else "O ventilador do lado direito parou durante a manhã."
                    ),
                    source="APP",
                    assigned_to=technician.id,
                    created_by=worker.id,
                )
                session.add(occurrence)

            if current_stock < Decimal("1800"):
                is_scheduled_demo = index == 1
                feed_request = FeedRequest(
                    organization_id=organization.id,
                    farm_id=farm.id,
                    flock_id=flock.id,
                    silo_id=silo.id,
                    feed_type_id=relevant_feed.id,
                    requested_quantity_kg=Decimal("5000"),
                    current_stock_kg=current_stock,
                    desired_delivery_date=(
                        today + timedelta(days=1)
                        if is_scheduled_demo
                        else today - timedelta(days=1)
                    ),
                    urgency="ATTENTION" if is_scheduled_demo else "URGENT",
                    reason="Reposição calculada pelo técnico após atualização do silo.",
                    status="SUBMITTED",
                    requested_by=technician.id,
                )
                session.add(feed_request)
                await session.flush()
                session.add(
                    FeedRequestStatusHistory(
                        organization_id=organization.id,
                        feed_request_id=feed_request.id,
                        previous_status=None,
                        new_status="SUBMITTED",
                        note=feed_request.reason,
                        created_by=technician.id,
                    )
                )
                if is_scheduled_demo:
                    scheduled_delivery = FeedDelivery(
                        organization_id=organization.id,
                        farm_id=farm.id,
                        flock_id=flock.id,
                        silo_id=silo.id,
                        feed_type_id=relevant_feed.id,
                        quantity_kg=feed_request.requested_quantity_kg,
                        scheduled_for=datetime.now(UTC) + timedelta(hours=18),
                        status="SCHEDULED",
                        source_reference="ROTA-DEMO-01",
                        notes="Entrega programada para o lote.",
                        created_by=technician.id,
                    )
                    session.add(scheduled_delivery)
                    await session.flush()
                    feed_request.status = "SCHEDULED"
                    feed_request.reviewed_by = technician.id
                    feed_request.linked_delivery_id = scheduled_delivery.id
                    session.add_all(
                        [
                            FeedRequestStatusHistory(
                                organization_id=organization.id,
                                feed_request_id=feed_request.id,
                                previous_status="SUBMITTED",
                                new_status="SCHEDULED",
                                note="Entrega incluída na programação regional.",
                                created_by=technician.id,
                            ),
                            FeedDeliveryStatusHistory(
                                organization_id=organization.id,
                                delivery_id=scheduled_delivery.id,
                                previous_status=None,
                                new_status="SCHEDULED",
                                note="Entrega incluída na programação regional.",
                                created_by=technician.id,
                            ),
                        ]
                    )

            if age_days >= 7:
                necropsy = Necropsy(
                    organization_id=organization.id,
                    farm_id=farm.id,
                    flock_id=flock.id,
                    occurred_at=datetime.combine(
                        flock.placed_at + timedelta(days=7), time(hour=10), tzinfo=UTC
                    ),
                    bird_age_days=7,
                    reason="SCHEDULED",
                    birds_evaluated=5,
                    technical_conclusion="Avaliação registrada para acompanhamento do lote.",
                    recommended_follow_up="Manter acompanhamento dos registros.",
                    responsible_user_id=technician.id,
                    created_by=technician.id,
                )
                session.add(necropsy)
                await session.flush()
                session.add(
                    NecropsyFinding(
                        organization_id=organization.id,
                        necropsy_id=necropsy.id,
                        category="Avaliação geral",
                        description="Registro demonstrativo de avaliação geral.",
                        severity="MILD",
                        created_by=technician.id,
                    )
                )

            if age_days >= 21:
                session.add(
                    SwabCollection(
                        organization_id=organization.id,
                        farm_id=farm.id,
                        flock_id=flock.id,
                        scheduled_for=datetime.combine(
                            flock.placed_at + timedelta(days=21), time(hour=9), tzinfo=UTC
                        ),
                        collected_at=datetime.combine(
                            flock.placed_at + timedelta(days=21),
                            time(hour=9, minute=30),
                            tzinfo=UTC,
                        ),
                        collection_type="SWAB",
                        sample_count=10,
                        laboratory="Laboratório Regional",
                        protocol_reference="PROTOCOLO-SWAB-01",
                        status="COMPLETED",
                        notes="Coleta registrada no cronograma do lote.",
                        responsible_user_id=technician.id,
                        created_by=technician.id,
                    )
                )

            session.add(
                TechnicalDiaryEntry(
                    organization_id=organization.id,
                    farm_id=farm.id,
                    flock_id=flock.id,
                    technician_id=technician.id,
                    entry_type="OBSERVATION",
                    description="Revisão dos dados do lote após contato com o granjeiro.",
                    findings="Indicadores revisados no painel.",
                    actions_taken="Manter rotina de acompanhamento.",
                    visibility="TEAM",
                    created_by=technician.id,
                )
            )

        # One explicitly overdue technical action makes the priority queue visible.
        first_flock = created_flocks[0]
        first_farm = created_farms[0]
        session.add(
            ScheduledActivity(
                organization_id=organization.id,
                team_id=team.id,
                farm_id=first_farm.id,
                flock_id=first_flock.id,
                activity_type="FOLLOW_UP",
                title="Retorno sobre ocorrência",
                description="Confirmar com o granjeiro as informações enviadas na ocorrência.",
                due_at=datetime.now(UTC) - timedelta(days=1),
                assigned_to=technicians[0].id,
                status="PENDING",
                priority="HIGH",
                execution_role="TECHNICIAN",
                all_day=False,
                created_by=technicians[0].id,
            )
        )

        await session.commit()
        print("Demo data created.")
        print("Password for all demo accounts:", DEMO_PASSWORD)
        print("Manager: manager@example.com")
        print("Technician: technician@example.com")
        print("Farm worker: worker@example.com")


def run() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    run()
