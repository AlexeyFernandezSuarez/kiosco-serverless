"""Normalización de los ítems que vienen de DynamoDB.

DynamoDB guarda los números como tipo `N` (sin distinción entre entero y decimal).
El `Decimal` aparece recién en Python porque boto3 lo usa para deserializar con la
API de *resource* (`table.scan()`), no porque la base guarde decimales.

Si esos `Decimal` llegan a Spark sin normalizar, la inferencia de esquema los toma
como `decimal(38,18)` y el Parquet no coincide con el catálogo de Athena. Por eso se
normalizan acá, en el borde, antes de construir los DataFrames.

Este módulo es puro y se prueba sin Spark ni AWS.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

# Campos que son cantidades o montos: siempre enteros en el dominio.
INTEGER_FIELDS = {"quantity", "units", "price_cents", "cost_cents", "unit_cost_cents"}


def normalize_item(item: dict[str, Any]) -> dict[str, Any]:
    """Convierte un ítem de DynamoDB en tipos simples de Python.

    Args:
        item: ítem tal como lo devuelve boto3 (puede traer `Decimal`).

    Returns:
        dict: ítem con los `Decimal` convertidos a `int` cuando el campo es una
        cantidad o un monto, y a `float` en cualquier otro caso.
    """
    normalized: dict[str, Any] = {}
    for key, value in item.items():
        if isinstance(value, Decimal):
            if key in INTEGER_FIELDS or value == value.to_integral_value():
                normalized[key] = int(value)
            else:
                normalized[key] = float(value)
        else:
            normalized[key] = value
    return normalized
