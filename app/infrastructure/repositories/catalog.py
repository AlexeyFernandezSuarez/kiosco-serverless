"""Repositorios del catálogo sobre DynamoDB (productos, proveedores y lotes).

Formas de ítem (ver `docs/data-model.md`):

    PRODUCT#<id>      / PROFILE                producto (gsi1: barcode-index)
    PRODUCT#<id>      / HIST#<ts>#<id>         historial de precios
    PRODUCT#<id>      / LOT#<vencimiento>#<id> lote (gsi2: expiry-index)
    SUPPLIER#<id>     / PROFILE                proveedor

Los lotes cuelgan del producto y se ordenan por vencimiento en la propia clave: FEFO
sale del orden natural, sin filtros ni ordenamientos en memoria.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

from app.domain.catalog import Lot, Product, Supplier
from app.infrastructure.dynamodb import BARCODE_INDEX, EXPIRY_INDEX


class DynamoProductRepository:
    """Productos e historial de precios."""

    def __init__(self, table) -> None:
        self._table = table

    def get(self, product_id: str) -> Product | None:
        """Devuelve el producto o `None`."""
        response = self._table.get_item(Key={"pk": f"PRODUCT#{product_id}", "sk": "PROFILE"})
        item = response.get("Item")
        return _to_product(item) if item else None

    def get_by_barcode(self, barcode: str) -> Product | None:
        """Busca por código de barras usando el índice `barcode-index`.

        El índice proyecta solo las claves y tres atributos (para no duplicar datos),
        así que después de encontrar el `product_id` se lee el ítem completo. Dos
        lecturas baratas contra un ítem de 1 KB; a cambio, el índice no se mantiene
        sincronizado con cada campo que agreguemos.
        """
        response = self._table.query(
            IndexName=BARCODE_INDEX,
            KeyConditionExpression="gsi1pk = :barcode",
            ExpressionAttributeValues={":barcode": f"BARCODE#{barcode}"},
            Limit=1,
        )
        items = response.get("Items", [])
        if not items:
            return None
        return self.get(items[0]["product_id"])

    def put(self, product: Product, previous_price_cents: int | None = None) -> None:
        """Persiste el producto y, si el precio cambió, agrega una fila de historial."""
        self._table.put_item(
            Item={
                "pk": f"PRODUCT#{product.product_id}",
                "sk": "PROFILE",
                "entity": "PRODUCT",
                "product_id": product.product_id,
                "barcode": product.barcode,
                "name": product.name,
                "category": product.category,
                "sale_price_cents": product.sale_price_cents,
                "margin_pct": product.margin_pct,
                "cost_cents": product.cost_cents,
                "avg_cost_cents": product.avg_cost_cents,
                "product_type": product.product_type,
                "brand": product.brand,
                "presentation": product.presentation,
                "gsi1pk": f"BARCODE#{product.barcode}",
                "gsi1sk": f"PRODUCT#{product.product_id}",
            }
        )
        if previous_price_cents is not None and previous_price_cents != product.sale_price_cents:
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            self._table.put_item(
                Item={
                    "pk": f"PRODUCT#{product.product_id}",
                    "sk": f"HIST#{now}#{uuid4().hex[:8]}",
                    "entity": "PRICE_HISTORY",
                    "product_id": product.product_id,
                    "at": now,
                    "previous_price_cents": previous_price_cents,
                    "new_price_cents": product.sale_price_cents,
                    "origin": "manual",
                }
            )

    def list_all(self) -> list[Product]:
        """Lista el catálogo.

        Un kiosco tiene cientos de productos, no millones: un `scan` filtrado por
        `entity` es más simple y más barato que mantener un índice extra.
        """
        response = self._table.scan(
            FilterExpression="entity = :entity",
            ExpressionAttributeValues={":entity": "PRODUCT"},
        )
        return [_to_product(item) for item in response.get("Items", [])]


class DynamoSupplierRepository:
    """Proveedores."""

    def __init__(self, table) -> None:
        self._table = table

    def get(self, supplier_id: str) -> Supplier | None:
        """Devuelve el proveedor o `None`."""
        response = self._table.get_item(Key={"pk": f"SUPPLIER#{supplier_id}", "sk": "PROFILE"})
        item = response.get("Item")
        return _to_supplier(item) if item else None

    def put(self, supplier: Supplier) -> None:
        """Crea o reemplaza el proveedor."""
        self._table.put_item(
            Item={
                "pk": f"SUPPLIER#{supplier.supplier_id}",
                "sk": "PROFILE",
                "entity": "SUPPLIER",
                "supplier_id": supplier.supplier_id,
                "business_name": supplier.business_name,
                "tax_id": supplier.tax_id,
                "phone": supplier.phone,
                "active": supplier.active,
            }
        )

    def list_all(self) -> list[Supplier]:
        """Lista los proveedores."""
        # Los registros anteriores a la baja lógica no tienen active: siguen activos.
        params = {
            "FilterExpression": "entity = :entity",
            "ExpressionAttributeValues": {":entity": "SUPPLIER"},
        }
        result = []
        while True:
            response = self._table.scan(**params)
            result.extend(
                _to_supplier(item) for item in response.get("Items", [])
                if item.get("active", True)
            )
            key = response.get("LastEvaluatedKey")
            if not key:
                return result
            params["ExclusiveStartKey"] = key


class DynamoLotRepository:
    """Lotes, ordenados por vencimiento dentro de cada producto."""

    def __init__(self, table) -> None:
        self._table = table

    def add(self, lot: Lot) -> None:
        """Registra el lote con la fecha de vencimiento en la sort key."""
        expiry = lot.expiry_date.isoformat()
        self._table.put_item(
            Item={
                "pk": f"PRODUCT#{lot.product_id}",
                "sk": f"LOT#{expiry}#{lot.lot_id}",
                "entity": "LOT",
                "lot_id": lot.lot_id,
                "product_id": lot.product_id,
                "supplier_id": lot.supplier_id,
                "quantity": lot.quantity,
                "unit_cost_cents": lot.unit_cost_cents,
                "expiry_date": expiry,
                "location": lot.location,
                "status": lot.status,
                "received_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "gsi2pk": f"EXPIRY#{expiry}",
                "gsi2sk": f"LOT#{lot.lot_id}#{lot.product_id}",
            }
        )

    def list_by_product(self, product_id: str) -> list[Lot]:
        """Devuelve los lotes del producto ordenados por vencimiento ascendente."""
        response = self._table.query(
            KeyConditionExpression="pk = :pk AND begins_with(sk, :prefix)",
            ExpressionAttributeValues={":pk": f"PRODUCT#{product_id}", ":prefix": "LOT#"},
        )
        return [_to_lot(item) for item in response.get("Items", [])]


def _to_product(item: dict) -> Product:
    return Product(
        product_id=item["product_id"],
        barcode=item["barcode"],
        name=item["name"],
        category=item.get("category", "GENERAL"),
        sale_price_cents=int(item["sale_price_cents"]),
        margin_pct=int(item.get("margin_pct", 0)),
        cost_cents=int(item.get("cost_cents", 0)),
        avg_cost_cents=int(item.get("avg_cost_cents", 0)),
        product_type=item.get("product_type", ""),
        brand=item.get("brand", ""),
        presentation=item.get("presentation", ""),
    )


def _to_supplier(item: dict) -> Supplier:
    return Supplier(
        supplier_id=item["supplier_id"],
        business_name=item["business_name"],
        tax_id=item.get("tax_id", ""),
        phone=item.get("phone", ""),
        active=bool(item.get("active", True)),
    )


def _to_lot(item: dict) -> Lot:
    return Lot(
        lot_id=item["lot_id"],
        product_id=item["product_id"],
        supplier_id=item.get("supplier_id", ""),
        quantity=int(item["quantity"]),
        unit_cost_cents=int(item["unit_cost_cents"]),
        expiry_date=date.fromisoformat(item["expiry_date"]),
        location=item.get("location", ""),
        status=item.get("status", "ACTIVE"),
    )


__all__ = [
    "DynamoLotRepository",
    "DynamoProductRepository",
    "DynamoSupplierRepository",
    "EXPIRY_INDEX",
]
