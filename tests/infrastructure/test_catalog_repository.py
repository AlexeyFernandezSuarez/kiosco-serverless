"""Pruebas de integración del catálogo contra DynamoDB simulado.

Cubren los dos patrones que más se rompieron durante el desarrollo:

- la búsqueda por código de barras pasa por un GSI con proyección mínima (hay que
  leer el ítem completo después de encontrar el `product_id`);
- los lotes se ordenan por vencimiento en la propia sort key, que es lo que hace que
  FEFO sea una consulta y no un filtro.
"""

from __future__ import annotations

from datetime import date

import boto3
import pytest
from moto import mock_aws

from app.domain.catalog import Lot, Product, Supplier
from app.infrastructure.repositories.catalog import (
    DynamoLotRepository,
    DynamoProductRepository,
    DynamoSupplierRepository,
)

TABLE = "kiosco-test"


@pytest.fixture
def table():
    """Tabla con los índices que usa el catálogo, bajo moto."""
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
                {"AttributeName": "gsi1pk", "AttributeType": "S"},
                {"AttributeName": "gsi1sk", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "barcode-index",
                    "KeySchema": [
                        {"AttributeName": "gsi1pk", "KeyType": "HASH"},
                        {"AttributeName": "gsi1sk", "KeyType": "RANGE"},
                    ],
                    "Projection": {
                        "ProjectionType": "INCLUDE",
                        "NonKeyAttributes": ["product_id", "name", "sale_price_cents"],
                    },
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        yield resource.Table(TABLE)


def _product(product_id: str = "prd_1", barcode: str = "7791234567890") -> Product:
    return Product(
        product_id=product_id,
        barcode=barcode,
        name="Leche entera 1L",
        category="LÁCTEOS",
        sale_price_cents=1_800,
        margin_pct=50,
        cost_cents=1_200,
        avg_cost_cents=1_200,
    )


def test_busqueda_por_codigo_devuelve_el_producto_completo(table) -> None:
    repo = DynamoProductRepository(table)
    repo.put(_product())

    found = repo.get_by_barcode("7791234567890")

    assert found is not None
    assert found.product_id == "prd_1"
    # El GSI proyecta solo tres atributos: el resto se lee del ítem completo.
    assert found.margin_pct == 50
    assert found.category == "LÁCTEOS"


def test_codigo_inexistente_devuelve_none(table) -> None:
    assert DynamoProductRepository(table).get_by_barcode("0000000000000") is None


def test_cambio_de_precio_deja_historial(table) -> None:
    repo = DynamoProductRepository(table)
    repo.put(_product())

    updated = Product(**{**_product().__dict__, "sale_price_cents": 2_000})
    repo.put(updated, previous_price_cents=1_800)

    history = table.query(
        KeyConditionExpression="pk = :pk AND begins_with(sk, :prefix)",
        ExpressionAttributeValues={":pk": "PRODUCT#prd_1", ":prefix": "HIST#"},
    )["Items"]
    assert len(history) == 1
    assert history[0]["previous_price_cents"] == 1_800
    assert history[0]["new_price_cents"] == 2_000


def test_lotes_ordenados_por_vencimiento(table) -> None:
    repo = DynamoLotRepository(table)
    for lot_id, expiry in (
        ("b", date(2027, 3, 1)),
        ("a", date(2026, 12, 20)),
        ("c", date(2026, 12, 15)),
    ):
        repo.add(Lot(lot_id, "prd_1", "sup_1", 5, 1_000, expiry))

    lots = repo.list_by_product("prd_1")

    assert [lot.lot_id for lot in lots] == ["c", "a", "b"]


def test_proveedores_ida_y_vuelta(table) -> None:
    repo = DynamoSupplierRepository(table)
    repo.put(Supplier("sup_1", "Distribuidora Sur", "30-12345678-9", "555-1234"))

    assert repo.get("sup_1").business_name == "Distribuidora Sur"
    assert len(repo.list_all()) == 1
