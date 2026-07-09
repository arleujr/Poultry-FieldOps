import hashlib
import uuid
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock_time
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.assistant.service import execute_intent
from poultry_fieldops.assistant.services import IntentExtractionService
from poultry_fieldops.audit.service import write_audit
from poultry_fieldops.config import get_settings
from poultry_fieldops.context import AuthContext
from poultry_fieldops.daily_records.schemas import DailyRecordCreate
from poultry_fieldops.daily_records.service import create_daily_record
from poultry_fieldops.integrations.language_models import build_language_model_provider
from poultry_fieldops.models import (
    Conversation,
    ConversationState,
    Farm,
    FeedDelivery,
    FeedStockSnapshot,
    FeedType,
    Flock,
    InboundMessage,
    MessageExtraction,
    Occurrence,
    OutboundMessage,
    PoultryHouse,
    Silo,
    User,
    WeightMeasurement,
)
from poultry_fieldops.outbox.service import enqueue_event
from poultry_fieldops.user_context import build_user_context
from poultry_fieldops.whatsapp.extraction import MessageExtractionService
from poultry_fieldops.whatsapp.parser import (
    MessageExtractionResult,
    normalize_text,
)
from poultry_fieldops.whatsapp.provider import ParsedWhatsAppEvent, WhatsAppProvider

settings = get_settings()
language_model_provider = build_language_model_provider(settings)
message_extraction_service = MessageExtractionService(language_model_provider)
intent_extraction_service = IntentExtractionService(language_model_provider)


def format_assistant_reply(response: str, data: dict[str, object]) -> str:
    items = data.get("items")
    if not isinstance(items, list) or not items:
        return response
    lines: list[str] = []
    for item in items[:10]:
        if not isinstance(item, dict):
            continue
        if item.get("farm") and item.get("house") and item.get("flock"):
            lines.append(f"- {item['farm']} — {item['house']} — lote {item['flock']}")
        elif item.get("title"):
            severity = f" ({item['severity']})" if item.get("severity") else ""
            lines.append(f"- {item['title']}{severity}")
        elif item.get("category"):
            status_value = f" — {item['status']}" if item.get("status") else ""
            lines.append(f"- {item['category']}{status_value}")
        elif item.get("available_stock_kg") is not None:
            lines.append(f"- estoque: {item['available_stock_kg']} kg")
    if not lines:
        return response
    suffix = "\n- demais itens disponíveis na aplicação" if len(items) > len(lines) else ""
    return f"{response}\n" + "\n".join(lines) + suffix


async def answer_operational_query(
    session: AsyncSession,
    provider: WhatsAppProvider,
    user: User,
    text: str,
    current_date: date,
    correlation_id: str,
) -> str | None:
    extracted = await intent_extraction_service.extract(text, current_date)
    if extracted.intent == "unknown":
        return None
    context = await build_user_context(session, user)
    response, data = await execute_intent(session, context, extracted)
    reply = format_assistant_reply(response, data)
    await write_audit(
        session,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        action="assistant.queried",
        entity_type="operational_assistant",
        entity_id=None,
        source="WHATSAPP",
        correlation_id=correlation_id,
        after={"intent": extracted.intent, "confidence": extracted.confidence},
    )
    await send_reply(session, provider, user, reply, correlation_id)
    return reply


async def store_inbound_event(
    session: AsyncSession,
    event: ParsedWhatsAppEvent,
    correlation_id: str,
) -> InboundMessage:
    existing = await session.scalar(
        select(InboundMessage).where(
            InboundMessage.provider_message_id == event.provider_message_id
        )
    )
    if existing is not None:
        return existing
    payload_hash = hashlib.sha256(repr(sorted(event.raw_payload.items())).encode()).hexdigest()
    message = InboundMessage(
        provider_message_id=event.provider_message_id,
        sender_phone=event.sender_phone,
        recipient_phone=event.recipient_phone,
        provider_timestamp=event.timestamp,
        message_type=event.message_type,
        raw_payload=event.raw_payload,
        normalized_content={"text": event.text} if event.text else {},
        media_reference=event.media_id,
        payload_hash=payload_hash,
    )
    session.add(message)
    await session.flush()
    # Organization is resolved during processing because unknown phone numbers are retained safely.
    return message


async def enqueue_inbound_message(
    session: AsyncSession,
    message: InboundMessage,
    correlation_id: str,
) -> None:
    # Unknown senders do not have an organization yet, so the message is processed directly by the webhook worker.
    message.processing_status = "QUEUED"
    if message.organization_id is not None:
        await enqueue_event(
            session,
            organization_id=message.organization_id,
            event_type="whatsapp.inbound",
            aggregate_type="inbound_message",
            aggregate_id=message.id,
            payload={"inbound_message_id": str(message.id)},
            correlation_id=correlation_id,
            idempotency_key=f"whatsapp-inbound:{message.provider_message_id}",
        )


async def get_or_create_conversation(session: AsyncSession, user: User) -> Conversation:
    now = datetime.now(UTC)
    conversation = await session.scalar(
        select(Conversation)
        .where(
            Conversation.organization_id == user.organization_id,
            Conversation.user_id == user.id,
            Conversation.external_reference == (user.phone or ""),
            Conversation.status == "ACTIVE",
            Conversation.expires_at > now,
        )
        .order_by(Conversation.created_at.desc())
    )
    if conversation is not None:
        conversation.expires_at = now + timedelta(minutes=settings.conversation_expiration_minutes)
        return conversation
    conversation = Conversation(
        organization_id=user.organization_id,
        user_id=user.id,
        external_reference=user.phone or "",
        status="ACTIVE",
        expires_at=now + timedelta(minutes=settings.conversation_expiration_minutes),
    )
    session.add(conversation)
    await session.flush()
    await set_conversation_state(session, conversation, "NEW", {})
    return conversation


async def latest_state(
    session: AsyncSession, conversation: Conversation
) -> ConversationState | None:
    state = await session.scalar(
        select(ConversationState)
        .where(
            ConversationState.conversation_id == conversation.id,
            ConversationState.expires_at > datetime.now(UTC),
        )
        .order_by(ConversationState.created_at.desc())
    )
    return state


async def set_conversation_state(
    session: AsyncSession,
    conversation: Conversation,
    state: str,
    context: dict[str, object],
) -> ConversationState:
    value = ConversationState(
        organization_id=conversation.organization_id,
        conversation_id=conversation.id,
        state=state,
        context=context,
        expires_at=datetime.now(UTC) + timedelta(minutes=settings.conversation_expiration_minutes),
    )
    session.add(value)
    return value


async def list_accessible_flocks(
    session: AsyncSession,
    context: AuthContext,
) -> list[tuple[Flock, PoultryHouse, Farm]]:
    query = (
        select(Flock, PoultryHouse, Farm)
        .join(PoultryHouse, PoultryHouse.id == Flock.poultry_house_id)
        .join(Farm, Farm.id == PoultryHouse.farm_id)
        .where(Flock.organization_id == context.organization_id, Flock.status == "ACTIVE")
    )
    if context.has_any_role("ADMIN"):
        pass
    elif context.has_any_role("MANAGER") and context.team_id is not None:
        query = query.where(Farm.team_id == context.team_id)
    else:
        query = query.where(Farm.id.in_(context.farm_ids))
    result = await session.execute(query.order_by(Farm.name, PoultryHouse.name))
    return list(result.tuples().all())


def choose_flock(
    flocks: list[tuple[Flock, PoultryHouse, Farm]],
    house_reference: str | None,
) -> tuple[Flock, PoultryHouse, Farm] | None:
    if len(flocks) == 1:
        return flocks[0]
    if house_reference:
        for row in flocks:
            if normalize_text(row[1].name).endswith(house_reference):
                return row
    return None


async def resolve_feed_context(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    farm_id: uuid.UUID,
    poultry_house_id: uuid.UUID,
    feed_type_reference: str | None,
) -> tuple[Silo | None, FeedType | None]:
    silo = await session.scalar(
        select(Silo)
        .where(
            Silo.organization_id == organization_id,
            Silo.farm_id == farm_id,
            Silo.active.is_(True),
        )
        .order_by(
            (Silo.poultry_house_id == poultry_house_id).desc(),
            Silo.name,
        )
    )
    feed_types = list(
        (
            await session.scalars(
                select(FeedType)
                .where(FeedType.organization_id == organization_id)
                .order_by(FeedType.name)
            )
        ).all()
    )
    if not feed_types:
        return silo, None
    if feed_type_reference:
        normalized_reference = normalize_text(feed_type_reference)
        for feed_type in feed_types:
            if normalized_reference in normalize_text(f"{feed_type.code} {feed_type.name}"):
                return silo, feed_type
    return silo, feed_types[0]


async def send_reply(
    session: AsyncSession,
    provider: WhatsAppProvider,
    user: User,
    text: str,
    correlation_id: str,
    interactive: bool = False,
) -> OutboundMessage:
    if interactive:
        provider_message_id = await provider.send_interactive_message(
            user.phone or "",
            text,
            [("confirm", "Confirmar"), ("correct", "Corrigir"), ("cancel", "Cancelar")],
        )
    else:
        provider_message_id = await provider.send_text_message(user.phone or "", text)
    outbound = OutboundMessage(
        organization_id=user.organization_id,
        provider_message_id=provider_message_id,
        recipient_phone=user.phone or "",
        message_type="interactive" if interactive else "text",
        content={"text": text},
        delivery_status="SENT",
        attempts=1,
        correlation_id=correlation_id,
    )
    session.add(outbound)
    return outbound


def extraction_context(extraction: MessageExtractionResult) -> dict[str, object]:
    return {
        "intent": extraction.intent,
        "record_date": extraction.record_date.isoformat() if extraction.record_date else None,
        "mortality_count": extraction.mortality_count,
        "cull_count": extraction.cull_count,
        "feed_stock_kg": str(extraction.feed_stock_kg)
        if extraction.feed_stock_kg is not None
        else None,
        "feed_stock_level_index": extraction.feed_stock_level_index,
        "feed_delivery_kg": str(extraction.feed_delivery_kg)
        if extraction.feed_delivery_kg is not None
        else None,
        "feed_request_kg": str(extraction.feed_request_kg)
        if extraction.feed_request_kg is not None
        else None,
        "feed_type_reference": extraction.feed_type_reference,
        "desired_delivery_date": extraction.desired_delivery_date.isoformat()
        if extraction.desired_delivery_date
        else None,
        "average_weight_g": str(extraction.average_weight_g)
        if extraction.average_weight_g is not None
        else None,
        "weight_sample_size": extraction.weight_sample_size,
        "poultry_house_reference": extraction.poultry_house_reference,
        "confidence": extraction.confidence,
    }


def extraction_from_context(context: dict[str, object]) -> MessageExtractionResult:
    record_date_value = context.get("record_date")
    desired_delivery_date_value = context.get("desired_delivery_date")
    return MessageExtractionResult(
        intent=str(context.get("intent", "unknown")),
        record_date=(
            datetime.fromisoformat(str(record_date_value)).date() if record_date_value else None
        ),
        mortality_count=(
            int(str(context["mortality_count"]))
            if context.get("mortality_count") is not None
            else None
        ),
        cull_count=(
            int(str(context["cull_count"])) if context.get("cull_count") is not None else None
        ),
        feed_stock_kg=(
            Decimal(str(context["feed_stock_kg"]))
            if context.get("feed_stock_kg") is not None
            else None
        ),
        feed_stock_level_index=(
            int(str(context["feed_stock_level_index"]))
            if context.get("feed_stock_level_index") is not None
            else None
        ),
        feed_delivery_kg=(
            Decimal(str(context["feed_delivery_kg"]))
            if context.get("feed_delivery_kg") is not None
            else None
        ),
        feed_request_kg=(
            Decimal(str(context["feed_request_kg"]))
            if context.get("feed_request_kg") is not None
            else None
        ),
        feed_type_reference=(
            str(context["feed_type_reference"]) if context.get("feed_type_reference") else None
        ),
        desired_delivery_date=(
            datetime.fromisoformat(str(desired_delivery_date_value)).date()
            if desired_delivery_date_value
            else None
        ),
        average_weight_g=(
            Decimal(str(context["average_weight_g"]))
            if context.get("average_weight_g") is not None
            else None
        ),
        weight_sample_size=(
            int(str(context["weight_sample_size"]))
            if context.get("weight_sample_size") is not None
            else None
        ),
        poultry_house_reference=(
            str(context["poultry_house_reference"])
            if context.get("poultry_house_reference")
            else None
        ),
        confidence=float(str(context.get("confidence", 0.8))),
    )


async def request_confirmation(
    session: AsyncSession,
    provider: WhatsAppProvider,
    user: User,
    conversation: Conversation,
    extraction: MessageExtractionResult,
    flock_row: tuple[Flock, PoultryHouse, Farm],
    correlation_id: str,
    extraction_id: uuid.UUID | None = None,
) -> str:
    flock, house, _farm = flock_row
    context = extraction_context(extraction)
    context.update({"flock_id": str(flock.id), "poultry_house_id": str(house.id)})
    if extraction_id is not None:
        context["extraction_id"] = str(extraction_id)
    await set_conversation_state(session, conversation, "AWAITING_CONFIRMATION", context)
    label = ""
    if extraction.mortality_count is not None:
        label = f"Mortalidade: {extraction.mortality_count} aves"
    elif extraction.cull_count is not None:
        label = f"Refugagem: {extraction.cull_count} aves"
    elif extraction.feed_stock_level_index is not None:
        label = f"Nível do silo: camada {extraction.feed_stock_level_index}"
    elif extraction.feed_stock_kg is not None:
        feed_type = f" ({extraction.feed_type_reference})" if extraction.feed_type_reference else ""
        label = f"Estoque de ração{feed_type}: {extraction.feed_stock_kg} kg"
    elif extraction.feed_delivery_kg is not None:
        feed_type = f" ({extraction.feed_type_reference})" if extraction.feed_type_reference else ""
        label = f"Entrega de ração{feed_type}: {extraction.feed_delivery_kg} kg"
    elif extraction.feed_request_kg is not None:
        feed_type = f" ({extraction.feed_type_reference})" if extraction.feed_type_reference else ""
        label = f"Solicitação de ração{feed_type}: {extraction.feed_request_kg} kg"
    elif extraction.average_weight_g is not None:
        sample = (
            f" · amostra de {extraction.weight_sample_size} aves"
            if extraction.weight_sample_size is not None
            else ""
        )
        label = f"Peso médio: {extraction.average_weight_g} g{sample}"
    elif extraction.intent == "start_occurrence_report":
        label = "Pedido de ajuda / ocorrência"
    text = (
        "Registro identificado:\n\n"
        f"{house.name}\n"
        f"Lote {flock.code}\n"
        f"Data: {extraction.record_date.strftime('%d/%m/%Y') if extraction.record_date else '-'}\n"
        f"{label}\n\n"
        "Confirma o registro?"
    )
    await send_reply(session, provider, user, text, correlation_id, interactive=True)
    return text


async def confirm_pending_action(
    session: AsyncSession,
    provider: WhatsAppProvider,
    user: User,
    conversation: Conversation,
    state: ConversationState,
    correlation_id: str,
) -> str:
    context_data = state.context
    flock_id = uuid.UUID(str(context_data["flock_id"]))
    house_id = uuid.UUID(str(context_data["poultry_house_id"]))
    flock = await session.get(Flock, flock_id)
    if flock is None:
        await set_conversation_state(session, conversation, "FAILED", {})
        text = "O lote não está mais disponível. Inicie um novo registro."
        await send_reply(session, provider, user, text, correlation_id)
        return text
    context = await build_user_context(session, user)
    record_date = datetime.fromisoformat(str(context_data["record_date"])).date()
    intent = str(context_data["intent"])
    house = await session.get(PoultryHouse, house_id)
    if house is None:
        raise RuntimeError("House not found")
    farm = await session.get(Farm, house.farm_id)
    if farm is None:
        raise RuntimeError("Farm not found")

    if intent == "start_occurrence_report":
        occurrence = Occurrence(
            organization_id=user.organization_id,
            team_id=farm.team_id,
            farm_id=farm.id,
            poultry_house_id=house.id,
            flock_id=flock.id,
            category="other",
            perceived_urgency="UNCLASSIFIED",
            status="AWAITING_TECHNICIAN",
            description="Pedido de ajuda recebido pelo WhatsApp.",
            source="WHATSAPP",
            created_by=user.id,
        )
        session.add(occurrence)
        await session.flush()
        await enqueue_event(
            session,
            organization_id=user.organization_id,
            event_type="occurrence.opened",
            aggregate_type="occurrence",
            aggregate_id=occurrence.id,
            payload={"occurrence_id": str(occurrence.id)},
            correlation_id=correlation_id,
            idempotency_key=f"occurrence-opened:{occurrence.id}",
        )
        text = "Pedido de ajuda registrado. A equipe técnica poderá responder pela plataforma."
    elif intent == "record_weight":
        average_weight = Decimal(str(context_data["average_weight_g"]))
        measurement = WeightMeasurement(
            organization_id=user.organization_id,
            flock_id=flock.id,
            poultry_house_id=house.id,
            measurement_date=record_date,
            bird_age_days=max(0, (record_date - flock.placed_at).days),
            average_weight_g=average_weight,
            sample_size=(
                int(str(context_data["weight_sample_size"]))
                if context_data.get("weight_sample_size") is not None
                else None
            ),
            source="WHATSAPP",
            confirmation_status="CONFIRMED",
            measured_at=datetime.combine(record_date, clock_time(hour=12), tzinfo=UTC),
            created_by=user.id,
        )
        session.add(measurement)
        await session.flush()
        await write_audit(
            session,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="weight_measurement.created",
            entity_type="weight_measurement",
            entity_id=measurement.id,
            source="WHATSAPP",
            correlation_id=correlation_id,
            after={"flock_id": str(flock.id), "average_weight_g": str(average_weight)},
        )
        text = "Pesagem confirmada e adicionada ao histórico do lote."
    elif intent in {"record_feed_stock", "record_feed_delivery", "request_feed"}:
        silo, feed_type = await resolve_feed_context(
            session,
            organization_id=user.organization_id,
            farm_id=farm.id,
            poultry_house_id=house.id,
            feed_type_reference=(
                str(context_data["feed_type_reference"])
                if context_data.get("feed_type_reference")
                else None
            ),
        )
        if silo is None or feed_type is None:
            await set_conversation_state(session, conversation, "FAILED", {})
            text = (
                "Não foi possível localizar o silo ou o tipo de ração. "
                "Atualize o cadastro pela aplicação e tente novamente."
            )
            await send_reply(session, provider, user, text, correlation_id)
            return text
        occurred_at = datetime.combine(record_date, clock_time(hour=12), tzinfo=UTC)
        if intent == "record_feed_stock":
            level_value = context_data.get("feed_stock_level_index")
            level_index = int(str(level_value)) if level_value is not None else None
            fill_percentage = None
            if level_index is not None:
                if level_index > silo.layer_count:
                    await set_conversation_state(session, conversation, "FAILED", {})
                    text = f"O silo possui {silo.layer_count} camadas cadastradas. Confira a informação e tente novamente."
                    await send_reply(session, provider, user, text, correlation_id)
                    return text
                fill_percentage = Decimal(level_index) * Decimal(100) / Decimal(silo.layer_count)
                if silo.capacity_kg is None:
                    await set_conversation_state(session, conversation, "FAILED", {})
                    text = "A capacidade do silo precisa estar cadastrada para estimar o estoque pela camada."
                    await send_reply(session, provider, user, text, correlation_id)
                    return text
                quantity_kg = silo.capacity_kg * fill_percentage / Decimal(100)
                measurement_method = "VISUAL_LAYER"
            else:
                quantity_kg = Decimal(str(context_data["feed_stock_kg"]))
                measurement_method = "ESTIMATED_KG"
            stock = FeedStockSnapshot(
                organization_id=user.organization_id,
                farm_id=farm.id,
                flock_id=flock.id,
                silo_id=silo.id,
                feed_type_id=feed_type.id,
                quantity_kg=quantity_kg,
                level_index=level_index,
                fill_percentage=fill_percentage,
                measured_at=occurred_at,
                measurement_method=measurement_method,
                data_quality="ESTIMATED",
                source="WHATSAPP",
                created_by=user.id,
            )
            session.add(stock)
            await session.flush()
            entity_id = stock.id
            action = "feed_stock_snapshot.created"
            text = "Estoque de ração confirmado e atualizado."
        elif intent == "record_feed_delivery":
            delivery = FeedDelivery(
                organization_id=user.organization_id,
                farm_id=farm.id,
                flock_id=flock.id,
                silo_id=silo.id,
                feed_type_id=feed_type.id,
                quantity_kg=Decimal(str(context_data["feed_delivery_kg"])),
                scheduled_for=occurred_at,
                delivered_at=occurred_at,
                status="DELIVERED",
                source_reference="WhatsApp",
                received_by=user.id,
                created_by=user.id,
            )
            session.add(delivery)
            await session.flush()
            entity_id = delivery.id
            action = "feed_delivery.created"
            text = "Entrega de ração confirmada e registrada."
        else:
            occurrence = Occurrence(
                organization_id=user.organization_id,
                team_id=farm.team_id,
                farm_id=farm.id,
                poultry_house_id=house.id,
                flock_id=flock.id,
                category="feed",
                perceived_urgency="UNCLASSIFIED",
                status="AWAITING_TECHNICIAN",
                description=(
                    "O granjeiro informou necessidade de reposição de ração pelo WhatsApp. "
                    f"Quantidade mencionada: {context_data.get('feed_request_kg')} kg."
                ),
                source="WHATSAPP",
                created_by=user.id,
            )
            session.add(occurrence)
            await session.flush()
            entity_id = occurrence.id
            action = "occurrence.created"
            text = "Aviso de ração enviado ao técnico responsável."
        await write_audit(
            session,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action=action,
            entity_type=action.rsplit(".", 1)[0],
            entity_id=entity_id,
            source="WHATSAPP",
            correlation_id=correlation_id,
            after={"flock_id": str(flock.id), "feed_type_id": str(feed_type.id)},
        )
    else:
        payload = DailyRecordCreate(
            flock_id=flock.id,
            poultry_house_id=house_id,
            record_date=record_date,
            mortality_count=int(str(context_data["mortality_count"]))
            if context_data.get("mortality_count") is not None
            else 0,
            cull_count=int(str(context_data["cull_count"]))
            if context_data.get("cull_count") is not None
            else 0,
            source="WHATSAPP",
            confirmation_status="CONFIRMED",
            client_generated_id=uuid.uuid4(),
            idempotency_key=f"whatsapp:{conversation.id}:{state.id}",
        )
        await create_daily_record(
            session,
            payload=payload,
            context=context,
            correlation_id=correlation_id,
        )
        text = "Registro confirmado e salvo."
    extraction_id_value = context_data.get("extraction_id")
    if extraction_id_value:
        extraction_record = await session.get(
            MessageExtraction, uuid.UUID(str(extraction_id_value))
        )
        if extraction_record is not None:
            extraction_record.confirmed_by = user.id
            extraction_record.confirmed_at = datetime.now(UTC)
    await set_conversation_state(session, conversation, "COMPLETED", {})
    await send_reply(session, provider, user, text, correlation_id)
    return text


async def process_inbound_message(
    session: AsyncSession,
    provider: WhatsAppProvider,
    message: InboundMessage,
    correlation_id: str,
) -> str:
    if message.processing_status == "PROCESSED":
        return "Mensagem já processada."
    user = await session.scalar(
        select(User).where(User.phone == message.sender_phone, User.active.is_(True))
    )
    if user is None:
        message.processing_status = "REJECTED"
        await session.commit()
        return "Telefone não cadastrado."
    message.organization_id = user.organization_id
    message.user_id = user.id
    conversation = await get_or_create_conversation(session, user)
    message.conversation_id = conversation.id
    state = await latest_state(session, conversation)
    text = str(message.normalized_content.get("text", "")).strip()
    normalized = normalize_text(text)

    if state and state.state == "AWAITING_FLOCK":
        context = await build_user_context(session, user)
        flocks = await list_accessible_flocks(session, context)
        house_match = next((part for part in normalized.split() if part.isdigit()), None)
        extraction = extraction_from_context(state.context)
        extraction.poultry_house_reference = house_match
        selected = choose_flock(flocks, house_match)
        if selected is None:
            response = (
                "Não foi possível identificar o aviário. Informe apenas o número, por exemplo: 2."
            )
            await send_reply(session, provider, user, response, correlation_id)
            message.processing_status = "PROCESSED"
            await session.commit()
            return response
        extraction_id_value = state.context.get("extraction_id")
        response = await request_confirmation(
            session,
            provider,
            user,
            conversation,
            extraction,
            selected,
            correlation_id,
            uuid.UUID(str(extraction_id_value)) if extraction_id_value else None,
        )
        message.processing_status = "PROCESSED"
        await session.commit()
        return response

    if state and state.state == "AWAITING_CONFIRMATION":
        if normalized in {"confirmar", "confirmo", "sim", "confirm", "1"}:
            response = await confirm_pending_action(
                session, provider, user, conversation, state, correlation_id
            )
            message.processing_status = "PROCESSED"
            await session.commit()
            return response
        if normalized in {"corrigir", "correcao", "correct", "2"}:
            await set_conversation_state(
                session, conversation, "AWAITING_CORRECTION", state.context
            )
            response = "Envie novamente a informação corrigida."
            await send_reply(session, provider, user, response, correlation_id)
            message.processing_status = "PROCESSED"
            await session.commit()
            return response
        if normalized in {"cancelar", "cancela", "cancel", "3"}:
            await set_conversation_state(session, conversation, "CANCELLED", {})
            response = "Registro cancelado."
            await send_reply(session, provider, user, response, correlation_id)
            message.processing_status = "PROCESSED"
            await session.commit()
            return response

    current_date = datetime.now(ZoneInfo(user.timezone)).date()
    persisted_extraction = await message_extraction_service.extract(
        session,
        organization_id=user.organization_id,
        text=text,
        current_date=current_date,
    )
    extraction = persisted_extraction.value
    message.extraction_id = persisted_extraction.record.id

    if extraction.intent == "unknown":
        assistant_reply = await answer_operational_query(
            session, provider, user, text, current_date, correlation_id
        )
        if assistant_reply is not None:
            message.processing_status = "PROCESSED"
            await session.commit()
            return assistant_reply
        response = (
            "Não foi possível identificar a solicitação. Envie uma informação como "
            "“mortalidade hoje 10 aves”, “o que aconteceu hoje?” ou “preciso de ajuda”."
        )
        await send_reply(session, provider, user, response, correlation_id)
        message.processing_status = "PROCESSED"
        await session.commit()
        return response

    context = await build_user_context(session, user)
    flocks = await list_accessible_flocks(session, context)
    if not flocks:
        response = "Nenhum lote ativo está atribuído a este usuário."
        await send_reply(session, provider, user, response, correlation_id)
        message.processing_status = "FAILED"
        await session.commit()
        return response

    selected = choose_flock(flocks, extraction.poultry_house_reference)
    if selected is None:
        options = "\n".join(f"- {house.name}: lote {flock.code}" for flock, house, _farm in flocks)
        pending = extraction_context(extraction)
        pending["extraction_id"] = str(persisted_extraction.record.id)
        await set_conversation_state(session, conversation, "AWAITING_FLOCK", pending)
        response = f"Informe o aviário para continuar:\n{options}"
        await send_reply(session, provider, user, response, correlation_id)
        message.processing_status = "PROCESSED"
        await session.commit()
        return response

    response = await request_confirmation(
        session,
        provider,
        user,
        conversation,
        extraction,
        selected,
        correlation_id,
        persisted_extraction.record.id,
    )
    message.processing_status = "PROCESSED"
    await session.commit()
    return response
