"""Pruebas de la normalización de ítems de DynamoDB (spec 005).

Existen por un bug real: boto3 devuelve `Decimal` aunque DynamoDB guarde enteros, y
Spark lo infería como `decimal(38,18)`, que no coincide con `bigint` en Athena.
"""

from __future__ import annotations

from decimal import Decimal

from pipelines.normalize import normalize_item


def test_cantidades_y_montos_quedan_enteros() -> None:
    item = {
        "quantity": Decimal("5"),
        "unit_cost_cents": Decimal("120000"),
        "units": Decimal("2"),
        "price_cents": Decimal("180000"),
        "cost_cents": Decimal("120000"),
    }

    normalized = normalize_item(item)

    assert all(isinstance(value, int) for value in normalized.values())
    assert normalized["quantity"] == 5


def test_decimal_no_entero_se_convierte_a_float() -> None:
    assert normalize_item({"factor": Decimal("1.5")})["factor"] == 1.5


def test_los_tipos_no_numericos_no_cambian() -> None:
    item = {"product_id": "prd_1", "expiry_date": "2026-12-18", "zero_cost": True}

    assert normalize_item(item) == item


def test_entero_grande_no_pierde_precision() -> None:
    value = Decimal("1234567890123456789")

    assert normalize_item({"quantity": value})["quantity"] == 1234567890123456789
