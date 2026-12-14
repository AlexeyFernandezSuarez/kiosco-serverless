"""Pruebas de las transformaciones Spark del batch (spec 005).

Se ejecutan con PySpark local. En CI no se instala Spark (pesa ~300 MB), así que el
módulo se salta cuando no está disponible; la verificación real se hace corriendo el
job de Glue contra AWS.
"""

from __future__ import annotations

from datetime import date

import pytest

pyspark = pytest.importorskip("pyspark")

from pyspark.sql import SparkSession  # noqa: E402

from pipelines.transformations import (  # noqa: E402
    daily_sales,
    expiring_lots,
    weighted_average_cost,
)


@pytest.fixture(scope="module")
def spark():
    # En Windows, Spark lanza el worker con `python` del sistema (alias de la Store).
    # Se le indica el intérprete del entorno actual antes de crear la sesión.
    import os
    import sys

    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

    session = (
        SparkSession.builder.master("local[1]")
        .appName("kiosco-test")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "1")
        .getOrCreate()
    )
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


def test_costo_promedio_ponderado(spark) -> None:
    lots = spark.createDataFrame(
        [
            {
                "product_id": "prd_1",
                "quantity": 10,
                "unit_cost_cents": 1_000,
                "expiry_date": "2027-01-10",
                "lot_id": "a",
            },
            {
                "product_id": "prd_1",
                "quantity": 30,
                "unit_cost_cents": 2_000,
                "expiry_date": "2027-02-10",
                "lot_id": "b",
            },
        ]
    )

    result = {row["product_id"]: row for row in weighted_average_cost(lots).collect()}

    # (10*1000 + 30*2000) / 40 = 1750
    assert result["prd_1"]["avg_cost_cents"] == 1_750
    assert result["prd_1"]["total_units"] == 40


def test_costo_promedio_ignora_lotes_vacios(spark) -> None:
    lots = spark.createDataFrame(
        [
            {
                "product_id": "prd_1",
                "quantity": 10,
                "unit_cost_cents": 1_000,
                "expiry_date": "2027-01-10",
                "lot_id": "a",
            },
            {
                "product_id": "prd_1",
                "quantity": 0,
                "unit_cost_cents": 9_999,
                "expiry_date": "2027-01-10",
                "lot_id": "b",
            },
        ]
    )

    row = weighted_average_cost(lots).collect()[0]

    assert row["avg_cost_cents"] == 1_000
    assert row["total_units"] == 10


def test_costo_cero_se_marca(spark) -> None:
    lots = spark.createDataFrame(
        [
            {
                "product_id": "prd_1",
                "quantity": 5,
                "unit_cost_cents": 0,
                "expiry_date": "2027-01-10",
                "lot_id": "a",
            }
        ]
    )

    row = weighted_average_cost(lots).collect()[0]

    assert row["avg_cost_cents"] == 0
    assert row["zero_cost"] is True


def test_agregado_de_ventas(spark) -> None:
    lines = spark.createDataFrame(
        [
            {"product_id": "prd_1", "units": 2, "price_cents": 1_500, "cost_cents": 1_000},
            {"product_id": "prd_1", "units": 1, "price_cents": 1_500, "cost_cents": 1_100},
        ]
    )

    row = daily_sales(lines).collect()[0]

    assert row["units"] == 3
    assert row["revenue_cents"] == 4_500
    assert row["cost_cents"] == 3_100
    assert row["margin_cents"] == 1_400


def test_vencimientos_en_ventana_y_con_nombre(spark) -> None:
    lots = spark.createDataFrame(
        [
            {
                "product_id": "prd_1",
                "lot_id": "a",
                "quantity": 5,
                "expiry_date": "2026-12-18",
                "unit_cost_cents": 1_000,
            },
            {
                "product_id": "prd_1",
                "lot_id": "b",
                "quantity": 5,
                "expiry_date": "2027-03-01",
                "unit_cost_cents": 1_000,
            },
            {
                "product_id": "prd_1",
                "lot_id": "c",
                "quantity": 0,
                "expiry_date": "2026-12-19",
                "unit_cost_cents": 1_000,
            },
        ]
    )
    products = spark.createDataFrame([{"product_id": "prd_1", "name": "Leche entera 1L"}])

    rows = expiring_lots(lots, products, date(2026, 12, 14), 7).collect()

    assert [row["lot_id"] for row in rows] == ["a"]
    assert rows[0]["product_name"] == "Leche entera 1L"
