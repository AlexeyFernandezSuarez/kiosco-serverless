"""Pruebas de integración de alertas contra DynamoDB simulado.

Existen por un bug real: el índice `status-index` es KEYS_ONLY, así que la consulta
devolvía solo claves y la vista reventaba al leer `product_name` o `expiry_date`.
Un doble en memoria no reproduce la proyección del índice; moto sí.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import boto3
import pytest
from moto import mock_aws

from app.infrastructure.repositories.alerts import DynamoAlertRepository

TABLE = "kiosco-test"


@pytest.fixture
def table():
    """Tabla con el mismo GSI de estado que la real, bajo moto."""
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")
        resource.create_table(
            TableName=TABLE,
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
                {"AttributeName": "gsi3pk", "AttributeType": "S"},
                {"AttributeName": "gsi3sk", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "status-index",
                    "KeySchema": [
                        {"AttributeName": "gsi3pk", "KeyType": "HASH"},
                        {"AttributeName": "gsi3sk", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "KEYS_ONLY"},
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        yield resource.Table(TABLE)


def _alert(alert_id: str = "alrt_lot_1") -> dict:
    return {
        "alert_id": alert_id,
        "lot_id": "lot_1",
        "product_id": "prd_1",
        "product_name": "Leche entera 1L",
        "expiry_date": date(2026, 12, 18),
        "quantity": 5,
        "status": "OPEN",
        "created_at": datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc),
    }


def test_list_open_devuelve_el_item_completo(table) -> None:
    repo = DynamoAlertRepository(table)
    repo.put(_alert())

    alerts = repo.list_open()

    assert len(alerts) == 1
    assert alerts[0]["product_name"] == "Leche entera 1L"
    assert alerts[0]["expiry_date"] == date(2026, 12, 18)
    assert alerts[0]["status"] == "OPEN"


def test_resolver_saca_la_alerta_del_indice(table) -> None:
    repo = DynamoAlertRepository(table)
    repo.put(_alert())

    repo.resolve("alrt_lot_1")

    assert repo.list_open() == []
    assert repo.get("alrt_lot_1")["status"] == "RESOLVED"


def test_crear_dos_veces_no_duplica(table) -> None:
    repo = DynamoAlertRepository(table)
    repo.put(_alert())
    repo.put(_alert())  # la condición attribute_not_exists evita el duplicado

    assert len(repo.list_open()) == 1
