"""Pruebas de la orquestación completa del batch con boto3 y DynamoDB (spec 005).

`pipelines.job.run` lee DynamoDB, transforma, escribe tres particiones Parquet y
aplica los resultados. Para probar la orquestación sin Spark local pesado se usan
DataFrames falsos que registran las escrituras y transformaciones equivalentes en
Python; las transformaciones reales de PySpark tienen su propia suite en
`test_transformations.py`.

La tabla DynamoDB es real para boto3 pero simulada con `moto`: así se verifican los
mismos tipos (`Decimal`), filtros por `entity`/`business_date`, actualizaciones de
costo promedio, alertas idempotentes y el registro de la corrida.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

import boto3
import pytest
from moto import mock_aws

from pipelines import transformations
from pipelines.job import run

NOW = datetime(2026, 12, 15, 6, 0, tzinfo=timezone.utc)


class FakeRow(dict):
    """Fila tipo Spark con `asDict()`, suficiente para `run` y `apply_results`."""

    def asDict(self) -> dict:
        return dict(self)


class FakeWriter:
    """Escritor que anota modo y ruta de cada partición en vez de tocar disco/S3."""

    def __init__(self, frame: FakeDataFrame) -> None:
        self._frame = frame
        self._mode = ""

    def mode(self, mode: str) -> FakeWriter:
        self._mode = mode
        return self

    def parquet(self, path: str) -> None:
        self._frame.writes.append(
            {
                "path": path,
                "mode": self._mode,
                "rows": [row.asDict() for row in self._frame.collect()],
            }
        )


class FakeDataFrame:
    """DataFrame mínimo con filas en memoria y escritura inspeccionable."""

    def __init__(self, rows: list[dict], writes: list[dict]) -> None:
        self.rows = [FakeRow(row) for row in rows]
        self.writes = writes

    @property
    def write(self) -> FakeWriter:
        return FakeWriter(self)

    def collect(self) -> list[FakeRow]:
        return [FakeRow(row) for row in self.rows]

    def count(self) -> int:
        return len(self.rows)


class FakeSpark:
    """Sesión Spark falsa: `createDataFrame` devuelve un DataFrame en memoria."""

    def __init__(self, writes: list[dict]) -> None:
        self.writes = writes
        self.created_rows: list[list[dict]] = []

    def createDataFrame(self, rows: list[dict], schema=None) -> FakeDataFrame:
        self.created_rows.append([dict(row) for row in rows])
        return FakeDataFrame([dict(row) for row in rows], self.writes)


def _fake_weighted_average_cost(lots_df: FakeDataFrame) -> FakeDataFrame:
    """Réplica en Python de la transformación de costos, con enteros ya normalizados."""
    grouped: dict[str, list[int]] = {}
    for row in lots_df.rows:
        assert isinstance(row["quantity"], int), "normalize_item debe convertir Decimal a int"
        if row["quantity"] <= 0:
            continue
        grouped.setdefault(row["product_id"], [0, 0])
        grouped[row["product_id"]][0] += row["quantity"] * row["unit_cost_cents"]
        grouped[row["product_id"]][1] += row["quantity"]

    rows = []
    for product_id, (weighted, units) in grouped.items():
        average = int(
            (Decimal(weighted) / Decimal(units)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        rows.append(
            {
                "product_id": product_id,
                "avg_cost_cents": average,
                "total_units": units,
                "zero_cost": average == 0,
            }
        )
    return FakeDataFrame(rows, lots_df.writes)


def _fake_daily_sales(lines_df: FakeDataFrame) -> FakeDataFrame:
    grouped: dict[str, dict[str, int]] = {}
    for row in lines_df.rows:
        assert isinstance(row["units"], int)
        acc = grouped.setdefault(
            row["product_id"], {"units": 0, "revenue_cents": 0, "cost_cents": 0}
        )
        acc["units"] += row["units"]
        acc["revenue_cents"] += row["units"] * row["price_cents"]
        acc["cost_cents"] += row["units"] * row["cost_cents"]

    rows = [
        {
            "product_id": product_id,
            "units": acc["units"],
            "revenue_cents": acc["revenue_cents"],
            "cost_cents": acc["cost_cents"],
            "margin_cents": acc["revenue_cents"] - acc["cost_cents"],
        }
        for product_id, acc in grouped.items()
    ]
    return FakeDataFrame(rows, lines_df.writes)


def _fake_expiring_lots(
    lots_df: FakeDataFrame,
    products_df: FakeDataFrame,
    today: date,
    window_days: int = 7,
) -> FakeDataFrame:
    limit = today.toordinal() + window_days
    names = {row["product_id"]: row["name"] for row in products_df.rows}
    rows = []
    for row in lots_df.rows:
        expiry = date.fromisoformat(row["expiry_date"])
        if row["quantity"] > 0 and today.toordinal() <= expiry.toordinal() <= limit:
            rows.append(
                {
                    "lot_id": row["lot_id"],
                    "product_id": row["product_id"],
                    "product_name": names.get(row["product_id"]),
                    "expiry_date": row["expiry_date"],
                    "quantity": row["quantity"],
                }
            )
    rows.sort(key=lambda row: row["expiry_date"])
    return FakeDataFrame(rows, lots_df.writes)


@pytest.fixture
def table():
    """Tabla `kiosco-prueba` en DynamoDB simulado por `moto`."""
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")
        tabla = resource.create_table(
            TableName="kiosco-prueba",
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
        yield tabla


@pytest.fixture
def datos_de_prueba(table):
    """Carga un kiosco chico: dos productos, tres lotes y tres líneas de venta."""
    items = [
        {
            "pk": "PRODUCT#prd_1",
            "sk": "PROFILE",
            "entity": "PRODUCT",
            "product_id": "prd_1",
            "name": "Leche entera 1L",
            "avg_cost_cents": 0,
        },
        {
            "pk": "PRODUCT#prd_2",
            "sk": "PROFILE",
            "entity": "PRODUCT",
            "product_id": "prd_2",
            "name": "Agua sin gas 500ml",
            "avg_cost_cents": 0,
        },
        {
            "pk": "PRODUCT#prd_1",
            "sk": "LOT#2026-12-18#lot_a",
            "entity": "LOT",
            "product_id": "prd_1",
            "lot_id": "lot_a",
            "quantity": 10,
            "unit_cost_cents": 1000,
            "expiry_date": "2026-12-18",
        },
        {
            "pk": "PRODUCT#prd_1",
            "sk": "LOT#2026-12-18#lot_b",
            "entity": "LOT",
            "product_id": "prd_1",
            "lot_id": "lot_b",
            "quantity": 0,
            "unit_cost_cents": 9999,
            "expiry_date": "2026-12-18",
        },
        {
            "pk": "PRODUCT#prd_2",
            "sk": "LOT#2027-03-01#lot_c",
            "entity": "LOT",
            "product_id": "prd_2",
            "lot_id": "lot_c",
            "quantity": 5,
            "unit_cost_cents": 0,
            "expiry_date": "2027-03-01",
        },
        {
            "pk": "SALE#sale_1",
            "sk": "LINE#prd_1#lot_a",
            "entity": "SALE_LINE",
            "sale_id": "sale_1",
            "product_id": "prd_1",
            "lot_id": "lot_a",
            "units": 2,
            "price_cents": 1500,
            "cost_cents": 1000,
            "business_date": "2026-12-15",
        },
        {
            "pk": "SALE#sale_2",
            "sk": "LINE#prd_1#lot_a",
            "entity": "SALE_LINE",
            "sale_id": "sale_2",
            "product_id": "prd_1",
            "lot_id": "lot_a",
            "units": 1,
            "price_cents": 1500,
            "cost_cents": 1100,
            "business_date": "2026-12-15",
        },
        {
            "pk": "SALE#sale_3",
            "sk": "LINE#prd_2#lot_c",
            "entity": "SALE_LINE",
            "sale_id": "sale_3",
            "product_id": "prd_2",
            "lot_id": "lot_c",
            "units": 99,
            "price_cents": 1000,
            "cost_cents": 500,
            "business_date": "2026-12-16",
        },
    ]
    for item in items:
        table.put_item(Item=item)
    return table


@pytest.fixture
def transformaciones_falsas(monkeypatch):
    """Reemplaza las tres transformaciones Spark por sus equivalentes en Python."""
    monkeypatch.setattr(transformations, "weighted_average_cost", _fake_weighted_average_cost)
    monkeypatch.setattr(transformations, "daily_sales", _fake_daily_sales)
    monkeypatch.setattr(transformations, "expiring_lots", _fake_expiring_lots)


def test_run_escribe_las_tres_particiones_y_actualiza_dynamodb(
    datos_de_prueba, transformaciones_falsas
) -> None:
    writes: list[dict] = []
    spark = FakeSpark(writes)

    resultado = run(
        spark,
        table=datos_de_prueba,
        lake_bucket="kiosco-lake-prueba",
        business_date=date(2026, 12, 15),
        now=NOW,
        window_days=7,
    )

    assert resultado.status == "SUCCESS"
    assert resultado.business_date == "2026-12-15"
    assert resultado.rows == {"costs": 2, "sales": 1, "expiry": 1}
    assert resultado.alerts_created == 1
    assert [escritura["path"] for escritura in writes] == [
        "s3a://kiosco-lake-prueba/costs/dt=2026-12-15",
        "s3a://kiosco-lake-prueba/sales/dt=2026-12-15",
        "s3a://kiosco-lake-prueba/expiry/dt=2026-12-15",
    ]
    assert all(escritura["mode"] == "overwrite" for escritura in writes)
    assert writes[0]["rows"] == [
        {
            "product_id": "prd_1",
            "avg_cost_cents": 1000,
            "total_units": 10,
            "zero_cost": False,
        },
        {
            "product_id": "prd_2",
            "avg_cost_cents": 0,
            "total_units": 5,
            "zero_cost": True,
        },
    ]
    assert writes[1]["rows"] == [
        {
            "product_id": "prd_1",
            "units": 3,
            "revenue_cents": 4500,
            "cost_cents": 3100,
            "margin_cents": 1400,
        }
    ]
    assert writes[2]["rows"] == [
        {
            "lot_id": "lot_a",
            "product_id": "prd_1",
            "product_name": "Leche entera 1L",
            "expiry_date": "2026-12-18",
            "quantity": 10,
        }
    ]

    prd_1 = datos_de_prueba.get_item(Key={"pk": "PRODUCT#prd_1", "sk": "PROFILE"})["Item"]
    prd_2 = datos_de_prueba.get_item(Key={"pk": "PRODUCT#prd_2", "sk": "PROFILE"})["Item"]
    assert int(prd_1["avg_cost_cents"]) == 1000
    assert int(prd_2["avg_cost_cents"]) == 0

    alerta = datos_de_prueba.get_item(Key={"pk": "ALERT#alrt_lot_a", "sk": "PROFILE"})["Item"]
    assert alerta["status"] == "OPEN"
    assert alerta["product_id"] == "prd_1"
    assert alerta["product_name"] == "Leche entera 1L"
    assert alerta["expiry_date"] == "2026-12-18"
    assert int(alerta["quantity"]) == 10
    assert alerta["gsi3pk"] == "STATUS#OPEN"

    corridas = datos_de_prueba.query(
        KeyConditionExpression="pk = :pk",
        ExpressionAttributeValues={":pk": "BATCH#2026-12-15"},
    )["Items"]
    assert len(corridas) == 1
    assert corridas[0]["status"] == "SUCCESS"
    assert corridas[0]["business_date"] == "2026-12-15"
    assert corridas[0]["rows"] == '{"costs": 2, "sales": 1, "expiry": 1}'
    assert int(corridas[0]["alerts_created"]) == 1


def test_run_es_idempotente_al_repetir_la_fecha(datos_de_prueba, transformaciones_falsas) -> None:
    writes: list[dict] = []
    spark = FakeSpark(writes)
    primera = run(
        spark,
        table=datos_de_prueba,
        lake_bucket="kiosco-lake-prueba",
        business_date=date(2026, 12, 15),
        now=NOW,
        window_days=7,
    )
    segunda = run(
        spark,
        table=datos_de_prueba,
        lake_bucket="kiosco-lake-prueba",
        business_date=date(2026, 12, 15),
        now=datetime(2026, 12, 15, 6, 30, tzinfo=timezone.utc),
        window_days=7,
    )

    assert primera.alerts_created == 1
    assert segunda.alerts_created == 0
    assert len(writes) == 6
    assert [escritura["path"] for escritura in writes[:3]] == [
        escritura["path"] for escritura in writes[3:]
    ]
    alertas = datos_de_prueba.scan(
        FilterExpression="entity = :entity",
        ExpressionAttributeValues={":entity": "ALERT"},
    )["Items"]
    assert len(alertas) == 1
    corridas = datos_de_prueba.query(
        KeyConditionExpression="pk = :pk",
        ExpressionAttributeValues={":pk": "BATCH#2026-12-15"},
    )["Items"]
    assert len(corridas) == 2
    assert {corrida["status"] for corrida in corridas} == {"SUCCESS"}
    assert [int(corrida["alerts_created"]) for corrida in corridas].count(1) == 1
    assert [int(corrida["alerts_created"]) for corrida in corridas].count(0) == 1


def test_run_registra_failed_si_falla_la_lectura() -> None:
    class FailingTable:
        def __init__(self) -> None:
            self.items: list[dict] = []

        def scan(self, **kwargs):
            raise RuntimeError("DynamoDB no responde")

        def put_item(self, Item, ConditionExpression=None):
            self.items.append(dict(Item))

        def update_item(self, **kwargs):
            raise AssertionError("No debería actualizar costos si falló la lectura")

    table = FailingTable()

    with pytest.raises(RuntimeError, match="DynamoDB no responde"):
        run(
            None,
            table=table,
            lake_bucket="kiosco-lake-prueba",
            business_date=date(2026, 12, 15),
            now=NOW,
        )

    assert len(table.items) == 1
    corrida = table.items[0]
    assert corrida["pk"] == "BATCH#2026-12-15"
    assert corrida["status"] == "FAILED"
    assert corrida["business_date"] == "2026-12-15"
    assert corrida["error"] == "DynamoDB no responde"
    assert corrida["rows"] == "{}"
