"""Pruebas de los efectos del batch sobre DynamoDB (spec 005).

Se prueba `apply_results` con una tabla falsa: costo promedio, alertas idempotentes y
registro de la corrida. No necesita Spark, así que corre siempre.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pipelines.job import RunResult, apply_results

NOW = datetime(2026, 12, 15, 3, 0, tzinfo=timezone.utc)


class ConditionalCheckFailedException(Exception):
    """Imita el error de DynamoDB cuando la condición no se cumple."""


class FakeTable:
    """Tabla mínima en memoria con lo que usa el batch."""

    def __init__(self) -> None:
        self.items: dict[tuple[str, str], dict] = {}

    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues) -> None:
        key = (Key["pk"], Key["sk"])
        item = self.items.setdefault(key, dict(Key))
        if "avg_cost_cents" in UpdateExpression:
            item["avg_cost_cents"] = ExpressionAttributeValues[":cost"]

    def put_item(self, Item, ConditionExpression: str | None = None) -> None:
        key = (Item["pk"], Item["sk"])
        if ConditionExpression == "attribute_not_exists(pk)" and key in self.items:
            raise ConditionalCheckFailedException("ya existe")
        self.items[key] = dict(Item)


def _run(status: str = "SUCCESS") -> RunResult:
    return RunResult(
        business_date="2026-12-14", status=status, rows={"costs": 1, "sales": 1, "expiry": 1}
    )


def test_actualiza_costo_promedio() -> None:
    table = FakeTable()
    table.items[("PRODUCT#prd_1", "PROFILE")] = {"pk": "PRODUCT#prd_1", "sk": "PROFILE"}

    apply_results(
        table,
        avg_costs=[{"product_id": "prd_1", "avg_cost_cents": 1_750}],
        alerts=[],
        run=_run(),
        now=NOW,
    )

    assert table.items[("PRODUCT#prd_1", "PROFILE")]["avg_cost_cents"] == 1_750


def test_las_alertas_no_se_duplican() -> None:
    table = FakeTable()
    alert = {
        "lot_id": "lot_1",
        "product_id": "prd_1",
        "product_name": "Leche",
        "expiry_date": "2026-12-18",
        "quantity": 5,
    }

    first = apply_results(table, avg_costs=[], alerts=[alert], run=_run(), now=NOW)
    second = apply_results(table, avg_costs=[], alerts=[alert], run=_run(), now=NOW)

    assert first == 1
    assert second == 0
    assert sum(1 for key in table.items if key[0].startswith("ALERT#")) == 1


def test_registra_la_corrida() -> None:
    table = FakeTable()

    apply_results(table, avg_costs=[], alerts=[], run=_run("FAILED"), now=NOW)

    runs = [item for key, item in table.items.items() if key[0] == "BATCH#2026-12-14"]
    assert len(runs) == 1
    assert runs[0]["status"] == "FAILED"
    assert runs[0]["business_date"] == "2026-12-14"
