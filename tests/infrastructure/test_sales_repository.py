"""Pruebas de integración del repositorio de ventas contra DynamoDB simulado.

Existen por un bug real: `table.meta.client` vuelve a serializar los valores y hacía
fallar cualquier condición numérica con "operand type: M". Un doble en memoria no
puede detectar eso; moto sí, porque ejecuta la transacción de verdad.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import boto3
import pytest
from moto import mock_aws

from app.domain.catalog import Lot
from app.domain.errors import ConflictError
from app.domain.sales import Sale, SaleLine
from app.infrastructure.repositories.sales import DynamoSaleRepository

TABLE = "kiosco-test"


@pytest.fixture
def table():
    """Tabla mínima con la misma clave que la real, bajo moto."""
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
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        yield resource.Table(TABLE)


def _lot(quantity: int = 2) -> Lot:
    return Lot(
        lot_id="lot_1",
        product_id="prd_1",
        supplier_id="sup_1",
        quantity=quantity,
        unit_cost_cents=1_000,
        expiry_date=date(2027, 1, 10),
    )


def _sale() -> tuple[Sale, SaleLine]:
    sale = Sale(
        sale_id="sale_1",
        user_id="usr_1",
        product_id="prd_1",
        units=1,
        revenue_cents=1_500,
        cost_cents=1_000,
        business_date=date(2026, 12, 14),
        at=datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc),
    )
    line = SaleLine(
        product_id="prd_1", lot_id="lot_1", units=1, price_cents=1_500, cost_cents=1_000
    )
    return sale, line


def test_la_venta_descuenta_una_unidad(table) -> None:
    table.put_item(
        Item={
            "pk": "PRODUCT#prd_1",
            "sk": "LOT#2027-01-10#lot_1",
            "entity": "LOT",
            "quantity": 2,
            "status": "ACTIVE",
        }
    )
    repo = DynamoSaleRepository(table)
    sale, line = _sale()

    repo.register(sale, line, _lot(quantity=2))

    item = table.get_item(Key={"pk": "PRODUCT#prd_1", "sk": "LOT#2027-01-10#lot_1"})["Item"]
    assert item["quantity"] == 1
    assert (
        table.get_item(Key={"pk": "SALE#sale_1", "sk": "PROFILE"})["Item"]["revenue_cents"] == 1_500
    )


def test_sin_stock_la_transaccion_se_cancela(table) -> None:
    table.put_item(
        Item={"pk": "PRODUCT#prd_1", "sk": "LOT#2027-01-10#lot_1", "entity": "LOT", "quantity": 0}
    )
    repo = DynamoSaleRepository(table)
    sale, line = _sale()

    with pytest.raises(ConflictError):
        repo.register(sale, line, _lot(quantity=0))

    assert "Item" not in table.get_item(Key={"pk": "SALE#sale_1", "sk": "PROFILE"})


def test_el_lote_agotado_queda_marcado(table) -> None:
    table.put_item(
        Item={"pk": "PRODUCT#prd_1", "sk": "LOT#2027-01-10#lot_1", "entity": "LOT", "quantity": 1}
    )
    repo = DynamoSaleRepository(table)
    sale, line = _sale()

    repo.register(sale, line, _lot(quantity=1))

    item = table.get_item(Key={"pk": "PRODUCT#prd_1", "sk": "LOT#2027-01-10#lot_1"})["Item"]
    assert item["quantity"] == 0
    assert item["status"] == "EXHAUSTED"
