import re
import unicodedata
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class MessageExtractionResult(BaseModel):
    intent: str
    record_date: date | None = None
    mortality_count: int | None = Field(default=None, ge=0)
    cull_count: int | None = Field(default=None, ge=0)
    feed_stock_kg: Decimal | None = Field(default=None, ge=0)
    feed_stock_level_index: int | None = Field(default=None, ge=0)
    feed_delivery_kg: Decimal | None = Field(default=None, ge=0)
    feed_request_kg: Decimal | None = Field(default=None, ge=0)
    feed_type_reference: str | None = None
    desired_delivery_date: date | None = None
    average_weight_g: Decimal | None = Field(default=None, gt=0)
    weight_sample_size: int | None = Field(default=None, gt=0)
    poultry_house_reference: str | None = None
    flock_reference: str | None = None
    confidence: float = Field(ge=0, le=1)
    requires_confirmation: bool = True
    parser: Literal["deterministic", "language_model", "fallback"] = "deterministic"


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.lower())
    return "".join(char for char in normalized if not unicodedata.combining(char)).strip()


def _quantity_kg(value: str, unit: str | None) -> Decimal:
    quantity = Decimal(value.replace(",", "."))
    if unit and unit.startswith(("t", "ton")):
        return quantity * Decimal(1000)
    return quantity


def _feed_type_reference(normalized: str) -> str | None:
    for reference in (
        "pre inicial",
        "pre-inicial",
        "inicial",
        "crescimento",
        "engorda",
        "abate",
        "final",
    ):
        if reference in normalized:
            return reference.replace("-", " ")
    return None


def parse_operational_message(text: str, current_date: date) -> MessageExtractionResult:
    normalized = normalize_text(text)
    record_date = current_date - timedelta(days=1) if "ontem" in normalized else current_date
    house_match = re.search(r"(?:aviario|galpao)\s*(?:n[ºo]?\s*)?(\d+)", normalized)
    house_reference = house_match.group(1) if house_match else None
    feed_type_reference = _feed_type_reference(normalized)

    mortality_patterns = [
        r"mortalidade\s+(?:aviario|galpao)\s*(?:n[ºo]?\s*)?\d+\s*(?:deu)?\s*[:=-]?\s*(\d+)",
        r"mortalidade(?:\s+hoje)?(?:\s+(?:foi|deu|esta em))?\s*[:=-]?\s*(\d+)",
        r"morreram\s*(\d+)",
        r"morreu\s*(\d+)",
        r"(\d+)\s*(?:aves?\s*)?mort[ao]s?",
    ]
    for pattern in mortality_patterns:
        match = re.search(pattern, normalized)
        if match:
            return MessageExtractionResult(
                intent="record_mortality",
                record_date=record_date,
                mortality_count=int(match.group(1)),
                poultry_house_reference=house_reference,
                confidence=0.96 if "mortalidade" in normalized else 0.91,
            )

    cull_match = re.search(
        r"(?:refuguei|refugo|refugagem)\s*(?:hoje)?\s*[:=-]?\s*(\d+)", normalized
    )
    if cull_match:
        return MessageExtractionResult(
            intent="record_culls",
            record_date=record_date,
            cull_count=int(cull_match.group(1)),
            poultry_house_reference=house_reference,
            confidence=0.94,
        )

    weight_match = re.search(
        r"(?:peso(?:\s+medio)?|pesagem)(?:\s+hoje)?\s*(?:foi|deu|esta em)?\s*[:=-]?\s*"
        r"(\d+(?:[.,]\d+)?)\s*(?:g|gramas?)",
        normalized,
    )
    if weight_match:
        sample_match = re.search(
            r"(?:pesei|amostra(?:\s+de)?|foram\s+pesadas?)\s*(\d+)\s*(?:aves?)?",
            normalized,
        )
        return MessageExtractionResult(
            intent="record_weight",
            record_date=record_date,
            average_weight_g=Decimal(weight_match.group(1).replace(",", ".")),
            weight_sample_size=int(sample_match.group(1)) if sample_match else None,
            poultry_house_reference=house_reference,
            confidence=0.96,
        )

    delivery_match = re.search(
        r"(?:chegou|recebi|recebemos|entregaram|entrega(?:\s+de)?)\s*"
        r"(\d+(?:[.,]\d+)?)\s*(kg|quilos?|t|ton|toneladas?)\b",
        normalized,
    )
    if delivery_match and ("racao" in normalized or feed_type_reference):
        return MessageExtractionResult(
            intent="record_feed_delivery",
            record_date=record_date,
            feed_delivery_kg=_quantity_kg(delivery_match.group(1), delivery_match.group(2)),
            feed_type_reference=feed_type_reference,
            poultry_house_reference=house_reference,
            confidence=0.94 if feed_type_reference else 0.82,
        )

    request_match = re.search(
        r"(?:preciso|solicito|pedir|pedido(?:\s+de)?)\s*(?:de\s+)?"
        r"(\d+(?:[.,]\d+)?)\s*(kg|quilos?|t|ton|toneladas?)\b",
        normalized,
    )
    if request_match and ("racao" in normalized or feed_type_reference):
        desired_date = current_date + timedelta(days=1) if "amanha" in normalized else None
        return MessageExtractionResult(
            intent="request_feed",
            record_date=record_date,
            feed_request_kg=_quantity_kg(request_match.group(1), request_match.group(2)),
            feed_type_reference=feed_type_reference,
            desired_delivery_date=desired_date,
            poultry_house_reference=house_reference,
            confidence=0.9 if feed_type_reference else 0.78,
        )

    stock_level_match = re.search(
        r"(?:silo|racao).*?(?:camada|anel)\s*(?:n[ºo]?\s*)?(\d+)",
        normalized,
    )
    if stock_level_match:
        return MessageExtractionResult(
            intent="record_feed_stock",
            record_date=record_date,
            feed_stock_level_index=int(stock_level_match.group(1)),
            feed_type_reference=feed_type_reference,
            poultry_house_reference=house_reference,
            confidence=0.93,
        )

    stock_match = re.search(
        r"(?:estoque|racao.*estoque).*?(\d+(?:[.,]\d+)?)\s*(kg|quilos?|t|ton|toneladas?)",
        normalized,
    )
    if stock_match:
        return MessageExtractionResult(
            intent="record_feed_stock",
            record_date=record_date,
            feed_stock_kg=_quantity_kg(stock_match.group(1), stock_match.group(2)),
            feed_type_reference=feed_type_reference,
            poultry_house_reference=house_reference,
            confidence=0.92 if feed_type_reference else 0.86,
        )

    if any(
        term in normalized
        for term in (
            "preciso de ajuda",
            "muita ave morta",
            "defecando liquido",
            "peito para cima",
            "acabou a racao",
        )
    ):
        return MessageExtractionResult(
            intent="start_occurrence_report",
            record_date=record_date,
            poultry_house_reference=house_reference,
            confidence=0.86,
        )

    return MessageExtractionResult(
        intent="unknown",
        record_date=record_date,
        poultry_house_reference=house_reference,
        confidence=0.2,
        parser="fallback",
    )
