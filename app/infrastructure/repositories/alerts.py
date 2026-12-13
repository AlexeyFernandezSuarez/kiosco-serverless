"""Repositorios de alertas de vencimiento y ofertas sobre DynamoDB.

Las alertas usan una clave determinista por lote (`ALERT#<lot_id>`), así que refrescar
la pantalla no duplica filas. El índice `status-index` mantiene la cola de abiertas
ordenada por antigüedad sin escanear la tabla.

Referencia: `docs/data-model.md`.
"""

from __future__ import annotations

from datetime import date, datetime

from botocore.exceptions import ClientError

from app.infrastructure.dynamodb import STATUS_INDEX


class DynamoAlertRepository:
    """Alertas de vencimiento."""

    def __init__(self, table) -> None:
        self._table = table

    def get(self, alert_id: str) -> dict | None:
        """Devuelve la alerta o `None`."""
        response = self._table.get_item(Key={"pk": f"ALERT#{alert_id}", "sk": "PROFILE"})
        item = response.get("Item")
        return _to_alert(item) if item else None

    def put(self, alert: dict) -> None:
        """Crea la alerta si no existe; si existe, no pisa el estado."""
        expiry = alert["expiry_date"]
        expiry_iso = expiry.isoformat() if isinstance(expiry, date) else str(expiry)
        created = alert["created_at"]
        created_iso = created.isoformat() if isinstance(created, datetime) else str(created)

        try:
            self._table.put_item(
                Item={
                    "pk": f"ALERT#{alert['alert_id']}",
                    "sk": "PROFILE",
                    "entity": "ALERT",
                    "alert_id": alert["alert_id"],
                    "lot_id": alert["lot_id"],
                    "product_id": alert["product_id"],
                    "product_name": alert["product_name"],
                    "expiry_date": expiry_iso,
                    "quantity": alert["quantity"],
                    "status": alert.get("status", "OPEN"),
                    "created_at": created_iso,
                    "gsi3pk": f"STATUS#{alert.get('status', 'OPEN')}",
                    "gsi3sk": f"ALERT#{created_iso}#{alert['alert_id']}",
                },
                ConditionExpression="attribute_not_exists(pk)",
            )
        except ClientError as exc:
            # Idempotencia: si otra petición creó la alerta primero, no es un error.
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise

    def list_open(self) -> list[dict]:
        """Lista las alertas abiertas usando el índice `status-index`.

        El índice es KEYS_ONLY a propósito (mantiene la escritura barata), así que la
        consulta devuelve solo las claves; con el `alert_id` que viaja en `pk` se lee
        el ítem completo. La cola de alertas es corta: unas pocas lecturas extra.
        """
        response = self._table.query(
            IndexName=STATUS_INDEX,
            KeyConditionExpression="gsi3pk = :status",
            ExpressionAttributeValues={":status": "STATUS#OPEN"},
        )
        alerts = []
        for item in response.get("Items", []):
            alert_id = str(item["pk"]).removeprefix("ALERT#")
            full = self.get(alert_id)
            if full is not None:
                alerts.append(full)
        return alerts

    def resolve(self, alert_id: str) -> None:
        """Marca la alerta como atendida y la saca del índice de abiertas."""
        self._table.update_item(
            Key={"pk": f"ALERT#{alert_id}", "sk": "PROFILE"},
            UpdateExpression="SET #s = :resolved, gsi3pk = :resolved_index",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":resolved": "RESOLVED",
                ":resolved_index": "STATUS#RESOLVED",
            },
        )


class DynamoOfferRepository:
    """Ofertas (combos) guardados."""

    def __init__(self, table) -> None:
        self._table = table

    def put(self, offer: dict) -> None:
        """Guarda la oferta con sus ítems embebidos."""
        created = offer["created_at"]
        created_iso = created.isoformat() if isinstance(created, datetime) else str(created)
        self._table.put_item(
            Item={
                "pk": f"OFFER#{offer['offer_id']}",
                "sk": "PROFILE",
                "entity": "OFFER",
                "offer_id": offer["offer_id"],
                "name": offer["name"],
                "combo_price_cents": offer["combo_price_cents"],
                "cost_cents": offer["cost_cents"],
                "margin_pct": offer["margin_pct"],
                "items": offer["items"],
                "created_at": created_iso,
            }
        )

    def list_all(self) -> list[dict]:
        """Lista las ofertas guardadas."""
        response = self._table.scan(
            FilterExpression="entity = :entity",
            ExpressionAttributeValues={":entity": "OFFER"},
        )
        return response.get("Items", [])


def _to_alert(item: dict) -> dict:
    """Normaliza la alerta: la fecha vuelve como `date`, no como texto."""
    expiry = item.get("expiry_date")
    return {
        "alert_id": item["alert_id"],
        "lot_id": item["lot_id"],
        "product_id": item["product_id"],
        "product_name": item.get("product_name", ""),
        "expiry_date": date.fromisoformat(expiry) if isinstance(expiry, str) else expiry,
        "quantity": int(item.get("quantity", 0)),
        "status": item.get("status", "OPEN"),
    }
