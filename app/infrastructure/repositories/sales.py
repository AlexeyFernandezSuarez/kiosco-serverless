"""Repositorio de ventas: la transacción que descuenta stock de verdad.

La venta, su línea y el descuento del lote van en una sola transacción de DynamoDB.
La condición `quantity > 0` es la que resuelve la concurrencia: si dos cajas venden la
última unidad al mismo tiempo, una gana y la otra recibe 409 (FR-4).

Referencia: `specs/features/003-venta-fefo/spec.md`.
"""

from __future__ import annotations

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

from app.domain.catalog import Lot
from app.domain.errors import ConflictError
from app.domain.sales import Sale, SaleLine

_serializer = TypeSerializer()


def _attr(value):
    """Serializa un valor Python al formato de la API de DynamoDB."""
    return _serializer.serialize(value)


class DynamoSaleRepository:
    """Ventas sobre la tabla única."""

    def __init__(self, table) -> None:
        self._table = table
        self._name = table.name
        # Cliente de bajo nivel propio: `table.meta.client` aplica la transformación
        # de documentos y vuelve a envolver los valores {S}/{N} como Map, con lo que
        # cualquier ConditionExpression numérica falla con "operand type: M".
        self._client = boto3.client("dynamodb", region_name=table.meta.client.meta.region_name)

    def list_by_date(self, business_date) -> list[dict]:
        """Lista las cabeceras de venta de una fecha comercial.

        Es un scan filtrado: el kiosco vende decenas de veces por día, no millones.
        """
        response = self._table.scan(
            FilterExpression="entity = :entity AND business_date = :date",
            ExpressionAttributeValues={
                ":entity": "SALE",
                ":date": business_date.isoformat()
                if hasattr(business_date, "isoformat")
                else str(business_date),
            },
        )
        return response.get("Items", [])

    def register(self, sale: Sale, line: SaleLine, lot: Lot) -> None:
        """Registra la venta y descuenta una unidad del lote en una transacción.

        Raises:
            ConflictError: si el lote ya no tiene stock disponible.
        """
        lot_key = {
            "pk": _attr(f"PRODUCT#{lot.product_id}"),
            "sk": _attr(f"LOT#{lot.expiry_date.isoformat()}#{lot.lot_id}"),
        }
        at = sale.at.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

        try:
            self._client.transact_write_items(
                TransactItems=[
                    {
                        "Update": {
                            "TableName": self._name,
                            "Key": lot_key,
                            "UpdateExpression": "SET quantity = quantity - :one",
                            "ConditionExpression": "quantity > :zero",
                            "ExpressionAttributeValues": {":one": _attr(1), ":zero": _attr(0)},
                        }
                    },
                    {
                        "Put": {
                            "TableName": self._name,
                            "Item": {
                                "pk": _attr(f"SALE#{sale.sale_id}"),
                                "sk": _attr("PROFILE"),
                                "entity": _attr("SALE"),
                                "sale_id": _attr(sale.sale_id),
                                "user_id": _attr(sale.user_id),
                                "product_id": _attr(sale.product_id),
                                "units": _attr(sale.units),
                                "revenue_cents": _attr(sale.revenue_cents),
                                "cost_cents": _attr(sale.cost_cents),
                                "business_date": _attr(sale.business_date.isoformat()),
                                "at": _attr(at),
                            },
                            "ConditionExpression": "attribute_not_exists(pk)",
                        }
                    },
                    {
                        "Put": {
                            "TableName": self._name,
                            "Item": {
                                "pk": _attr(f"SALE#{sale.sale_id}"),
                                "sk": _attr(f"LINE#{line.product_id}#{line.lot_id}"),
                                "entity": _attr("SALE_LINE"),
                                "product_id": _attr(line.product_id),
                                "lot_id": _attr(line.lot_id),
                                "units": _attr(line.units),
                                "price_cents": _attr(line.price_cents),
                                "cost_cents": _attr(line.cost_cents),
                                "business_date": _attr(sale.business_date.isoformat()),
                            },
                        }
                    },
                ]
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise ConflictError("Ese producto se quedó sin stock. Volvé a escanear.") from exc
            raise

        # FR-8: el lote agotado se conserva pero se marca. Es best-effort: si falla,
        # el stock ya está descontado y el dato sigue siendo correcto.
        if lot.quantity == 1:
            try:
                self._client.update_item(
                    TableName=self._name,
                    Key=lot_key,
                    UpdateExpression="SET #s = :exhausted",
                    ConditionExpression="quantity = :zero",
                    ExpressionAttributeNames={"#s": "status"},
                    ExpressionAttributeValues={
                        ":exhausted": _attr("EXHAUSTED"),
                        ":zero": _attr(0),
                    },
                )
            except ClientError:
                pass
