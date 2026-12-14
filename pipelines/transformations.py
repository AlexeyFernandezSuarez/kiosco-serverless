"""Transformaciones del batch nocturno con PySpark.

Este módulo reemplaza la lógica del COBOL original. Las funciones reciben y devuelven
DataFrames: no leen S3, no crean la sesión y no dependen de Glue, así que se pueden
probar con datos chicos en una SparkSession local.

Reglas que se respetan:
- El costo promedio ponderado usa solo lotes con cantidad mayor que cero.
- El dinero se mantiene en centavos (enteros); el redondeo es half-up al convertir.
- La fecha de negocio entra como parámetro: nunca se lee el reloj acá.

Referencia: `specs/features/005-batch-lake/spec.md`.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - solo tipos, evita exigir pyspark para importar
    from pyspark.sql import DataFrame


def _f():
    """Importa las funciones de Spark en el momento, no al importar el módulo."""
    from pyspark.sql import functions as F

    return F


def weighted_average_cost(lots: DataFrame) -> DataFrame:
    """Costo promedio ponderado por producto (FR-2).

    Fórmula: `sum(quantity * unit_cost_cents) / sum(quantity)` sobre lotes con
    cantidad mayor que cero, igual que `2150-CALCULAR-Y-GRABAR` del COBOL.

    Args:
        lots: DataFrame con `product_id`, `quantity`, `unit_cost_cents`.

    Returns:
        DataFrame con `product_id`, `avg_cost_cents`, `total_units`, `zero_cost`.
    """
    F = _f()
    weighted = F.sum(F.col("quantity") * F.col("unit_cost_cents"))
    units = F.sum(F.col("quantity"))

    return (
        lots.filter(F.col("quantity") > 0)
        .groupBy("product_id")
        .agg(
            F.round(weighted / units).cast("long").alias("avg_cost_cents"),
            units.cast("long").alias("total_units"),
        )
        .withColumn("zero_cost", F.col("avg_cost_cents") == 0)
    )


def daily_sales(lines: DataFrame) -> DataFrame:
    """Agrega las ventas del día por producto (FR-4).

    Args:
        lines: DataFrame con `product_id`, `units`, `price_cents`, `cost_cents`.

    Returns:
        DataFrame con `product_id`, `units`, `revenue_cents`, `cost_cents`,
        `margin_cents`.
    """
    F = _f()
    return (
        lines.groupBy("product_id")
        .agg(
            F.sum("units").cast("long").alias("units"),
            F.sum(F.col("units") * F.col("price_cents")).cast("long").alias("revenue_cents"),
            F.sum(F.col("units") * F.col("cost_cents")).cast("long").alias("cost_cents"),
        )
        .withColumn("margin_cents", F.col("revenue_cents") - F.col("cost_cents"))
    )


def expiring_lots(
    lots: DataFrame,
    products: DataFrame,
    today: date,
    window_days: int = 7,
) -> DataFrame:
    """Selecciona los lotes que vencen dentro de la ventana (FR-5).

    Args:
        lots: DataFrame con `lot_id`, `product_id`, `quantity`, `expiry_date`.
        products: DataFrame con `product_id`, `name`.
        today: fecha de negocio.
        window_days: días hacia adelante.

    Returns:
        DataFrame con los lotes por vencer y el nombre del producto, ordenado por
        vencimiento.
    """
    F = _f()
    limit = (today + timedelta(days=window_days)).isoformat()
    start = today.isoformat()

    return (
        lots.filter(
            (F.col("quantity") > 0)
            & (F.col("expiry_date") >= start)
            & (F.col("expiry_date") <= limit)
        )
        .join(products.select("product_id", "name"), on="product_id", how="left")
        .select(
            "lot_id",
            "product_id",
            F.col("name").alias("product_name"),
            "expiry_date",
            "quantity",
        )
        .orderBy("expiry_date")
    )
