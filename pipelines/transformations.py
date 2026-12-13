"""Transformaciones del batch nocturno (PySpark).

Este módulo concentra la lógica analítica que antes vivía en COBOL. Las funciones son
puras respecto de Spark: reciben DataFrames y devuelven DataFrames. No leen ni escriben
S3, no crean sesiones y no dependen de Glue, para poder probarlas con datos chicos.

Reglas de negocio que se respetan acá:
- El costo promedio ponderado usa solo lotes con cantidad mayor que cero.
- El dinero se mantiene en centavos (enteros); no se convierte a decimales en el pipeline.
- La fecha de negocio (`business_date`) es local (America/Argentina/Buenos_Aires), no UTC.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - solo para tipos, evita exigir pyspark en tests
    from pyspark.sql import DataFrame


def weighted_average_cost(lots: DataFrame) -> DataFrame:
    """Calcula el costo promedio ponderado por producto.

    Fórmula: `sum(quantity * unit_cost_cents) / sum(quantity)` sobre lotes con
    `quantity > 0`. Es la misma regla que implementaba `legacy/cobol/batchcosto.cob`
    en las secciones `2000-PROCESAR-COSTOS` y `2150-CALCULAR-Y-GRABAR`.

    Args:
        lots: DataFrame con columnas `product_id`, `quantity`, `unit_cost_cents`.

    Returns:
        DataFrame con `product_id`, `avg_cost_cents`, `total_units`,
        `zero_cost` (bool, verdadero si el costo resultante es cero).

    Raises:
        ValueError: si faltan columnas obligatorias.
    """
    # TODO(new-ai-project): implementar (FR-2 de 005-batch-lake).
    raise NotImplementedError("Pendiente: weighted_average_cost (ver spec 005)")


def daily_sales(sales: DataFrame) -> DataFrame:
    """Agrega las ventas del día por producto.

    Args:
        sales: DataFrame con `business_date`, `product_id`, `units`,
            `revenue_cents`, `cost_cents`.

    Returns:
        DataFrame con `product_id`, `units`, `revenue_cents`, `cost_cents`,
        `margin_cents`.
    """
    # TODO(new-ai-project): implementar (FR-4 de 005-batch-lake).
    raise NotImplementedError("Pendiente: daily_sales (ver spec 005)")


def expiring_lots(lots: DataFrame, today: str, window_days: int = 7) -> DataFrame:
    """Selecciona los lotes que vencen dentro de la ventana configurada.

    Args:
        lots: DataFrame con `lot_id`, `product_id`, `quantity`, `expiry_date`.
        today: fecha de negocio en formato `YYYY-MM-DD`.
        window_days: días hacia adelante a considerar.

    Returns:
        DataFrame con los lotes por vencer, ordenados por `expiry_date`.
    """
    # TODO(new-ai-project): implementar (FR-5 de 005-batch-lake).
    raise NotImplementedError("Pendiente: expiring_lots (ver spec 005)")
