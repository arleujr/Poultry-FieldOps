from datetime import date, timedelta
from decimal import Decimal

import pytest

from poultry_fieldops.whatsapp.parser import parse_operational_message


@pytest.mark.parametrize(
    ("message", "intent", "value"),
    [
        ("mortalidade hoje 10 aves", "record_mortality", 10),
        ("ontem morreram 7", "record_mortality", 7),
        ("morreu 10", "record_mortality", 10),
        ("mortalidade galpão 2: 15", "record_mortality", 15),
    ],
)
def test_mortality_parser(message: str, intent: str, value: int) -> None:
    today = date(2026, 7, 8)
    result = parse_operational_message(message, today)
    assert result.intent == intent
    assert result.mortality_count == value
    if "ontem" in message:
        assert result.record_date == today - timedelta(days=1)
    if "galpão 2" in message:
        assert result.poultry_house_reference == "2"


def test_feed_stock_parser() -> None:
    result = parse_operational_message("estoque de ração 580 kg", date(2026, 7, 8))
    assert result.intent == "record_feed_stock"
    assert result.feed_stock_kg == Decimal("580")


def test_feed_stock_layer_parser() -> None:
    result = parse_operational_message("o silo está na camada 4", date(2026, 7, 8))
    assert result.intent == "record_feed_stock"
    assert result.feed_stock_level_index == 4


def test_ambiguous_feed_quantity_is_not_assumed_as_consumption() -> None:
    result = parse_operational_message("ração hoje 580 kg", date(2026, 7, 8))
    assert result.intent == "unknown"


def test_unknown_intent_is_not_confirmed() -> None:
    result = parse_operational_message("mensagem sem contexto", date(2026, 7, 8))
    assert result.intent == "unknown"
    assert result.confidence < 0.5


def test_weight_parser_with_sample() -> None:
    result = parse_operational_message(
        "peso médio hoje 1036 gramas, pesei 100 aves", date(2026, 7, 8)
    )
    assert result.intent == "record_weight"
    assert result.average_weight_g == Decimal("1036")
    assert result.weight_sample_size == 100


def test_feed_delivery_parser_converts_tonnes() -> None:
    result = parse_operational_message(
        "chegou 6 toneladas da ração inicial ontem", date(2026, 7, 8)
    )
    assert result.intent == "record_feed_delivery"
    assert result.feed_delivery_kg == Decimal("6000")
    assert result.feed_type_reference == "inicial"
    assert result.record_date == date(2026, 7, 7)


def test_feed_request_parser() -> None:
    result = parse_operational_message(
        "preciso de 5 toneladas de ração crescimento amanhã", date(2026, 7, 8)
    )
    assert result.intent == "request_feed"
    assert result.feed_request_kg == Decimal("5000")
    assert result.feed_type_reference == "crescimento"
    assert result.desired_delivery_date == date(2026, 7, 9)
