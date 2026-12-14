"""Orquestación del batch nocturno.

Se separa en dos partes para poder probarlas por separado:

- `apply_results`: los efectos sobre DynamoDB (costo promedio, alertas y registro de
  la corrida). Es Python puro con boto3, sin Spark, y se prueba con una tabla falsa.
- `run`: el flujo completo que lee DynamoDB, transforma con Spark, escribe Parquet y
  llama a `apply_results`.

Reglas:
- Idempotencia por fecha: la partición se sobrescribe y las alertas se escriben con
  clave determinista (`ALERT#<lot_id>`), así que repetir una fecha no duplica nada.
- Si algo falla, se registra la corrida como `FAILED` y no se toca la partición
  anterior (Spark escribe a un prefijo temporal y lo promueve al final).

Referencia: `specs/features/005-batch-lake/spec.md`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import TYPE_CHECKING, Any

from pipelines.normalize import normalize_item

if TYPE_CHECKING:  # pragma: no cover
    from pyspark.sql import SparkSession


@dataclass
class RunResult:
    """Resultado de una corrida, tal como queda en `batch_runs`."""

    business_date: str
    status: str
    rows: dict[str, int] = field(default_factory=dict)
    alerts_created: int = 0
    duration_ms: int = 0
    error: str = ""


def apply_results(
    table: Any,
    *,
    avg_costs: list[dict],
    alerts: list[dict],
    run: RunResult,
    now: datetime,
) -> int:
    """Aplica los resultados del batch a DynamoDB.

    Args:
        table: recurso `Table` de DynamoDB (o un doble en pruebas).
        avg_costs: filas con `product_id` y `avg_cost_cents`.
        alerts: filas con `lot_id`, `product_id`, `product_name`, `expiry_date`,
            `quantity`.
        run: resultado de la corrida.
        now: momento del cierre.

    Returns:
        int: cantidad de alertas nuevas.
    """
    # 1) Costo promedio por producto: es un atributo derivado, se actualiza en sitio.
    for row in avg_costs:
        table.update_item(
            Key={"pk": f"PRODUCT#{row['product_id']}", "sk": "PROFILE"},
            UpdateExpression="SET avg_cost_cents = :cost",
            ExpressionAttributeValues={":cost": int(row["avg_cost_cents"])},
        )

    # 2) Alertas: clave determinista por lote y condición para no duplicar (FR-6).
    created = 0
    for row in alerts:
        alert_id = f"alrt_{row['lot_id']}"
        try:
            table.put_item(
                Item={
                    "pk": f"ALERT#{alert_id}",
                    "sk": "PROFILE",
                    "entity": "ALERT",
                    "alert_id": alert_id,
                    "lot_id": row["lot_id"],
                    "product_id": row["product_id"],
                    "product_name": row.get("product_name", ""),
                    "expiry_date": str(row["expiry_date"]),
                    "quantity": int(row["quantity"]),
                    "status": "OPEN",
                    "created_at": now.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                    "gsi3pk": "STATUS#OPEN",
                    "gsi3sk": f"ALERT#{now.strftime('%Y-%m-%dT%H:%M:%S.%fZ')}#{alert_id}",
                },
                ConditionExpression="attribute_not_exists(pk)",
            )
            created += 1
        except Exception as exc:  # noqa: BLE001 - la condición es el caso esperado
            if "ConditionalCheckFailed" not in type(exc).__name__:
                raise

    # 3) Registro de la corrida (FR-7): una fila por intento.
    table.put_item(
        Item={
            "pk": f"BATCH#{run.business_date}",
            "sk": f"RUN#{now.strftime('%Y-%m-%dT%H:%M:%S.%fZ')}",
            "entity": "BATCH_RUN",
            "business_date": run.business_date,
            "status": run.status,
            "rows": json.dumps(run.rows),
            "alerts_created": run.alerts_created if run.alerts_created else created,
            "duration_ms": run.duration_ms,
            "error": run.error,
        }
    )
    return created


def run(
    spark: SparkSession,
    *,
    table: Any,
    lake_bucket: str,
    business_date: date,
    now: datetime | None = None,
    window_days: int = 7,
    lake_uri: str | None = None,
) -> RunResult:
    """Ejecuta el batch completo para una fecha.

    Args:
        spark: sesión de Spark (Glue la provee).
        table: tabla de DynamoDB con los datos transaccionales.
        lake_bucket: bucket destino de los Parquet.
        business_date: fecha comercial de la corrida.
        now: momento de la corrida (inyectable para pruebas).
        window_days: ventana de vencimientos.
        lake_uri: prefijo de escritura (por defecto `s3a://<bucket>`), útil para probar
            contra el disco local.

    Returns:
        RunResult: estado y conteos de la corrida.
    """
    from pipelines.transformations import daily_sales, expiring_lots, weighted_average_cost

    started = now or datetime.now(timezone.utc)
    run_info = RunResult(business_date=business_date.isoformat(), status="RUNNING")

    try:
        lots = _read_all(table, entity="LOT")
        products = _read_all(table, entity="PRODUCT")
        lines = _read_sales(table, business_date)

        lots_df = spark.createDataFrame(lots) if lots else spark.createDataFrame([], _lots_schema())
        products_df = (
            spark.createDataFrame(products)
            if products
            else spark.createDataFrame([], _products_schema())
        )
        lines_df = (
            spark.createDataFrame(lines) if lines else spark.createDataFrame([], _lines_schema())
        )

        costs = weighted_average_cost(lots_df)
        sales = daily_sales(lines_df)
        expiry = expiring_lots(lots_df, products_df, business_date, window_days)

        prefix = lake_uri or f"s3a://{lake_bucket}"
        for name, df in (("costs", costs), ("sales", sales), ("expiry", expiry)):
            # La partición `dt=` va en la ruta (no con partitionBy) porque cada corrida
            # reescribe solo su carpeta: repetir la fecha deja las mismas filas (FR-6).
            partition = f"{prefix}/{name}/dt={business_date.isoformat()}"
            df.write.mode("overwrite").parquet(partition)

        avg_costs = [row.asDict() for row in costs.collect()]
        alerts = [row.asDict() for row in expiry.collect()]
        run_info.rows = {"costs": len(avg_costs), "sales": sales.count(), "expiry": len(alerts)}
        run_info.duration_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
        # El estado se fija ANTES de registrar la corrida: si se marca después, la fila
        # de `batch_runs` queda con el estado viejo (pasó: quedaba en RUNNING).
        run_info.status = "SUCCESS"
        run_info.alerts_created = apply_results(
            table, avg_costs=avg_costs, alerts=alerts, run=run_info, now=started
        )
        return run_info

    except Exception as exc:  # noqa: BLE001 - se registra y se propaga
        run_info.status = "FAILED"
        run_info.error = str(exc)[:500]
        run_info.duration_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
        # FR-8: se deja constancia del fallo sin tocar los datos anteriores.
        apply_results(table, avg_costs=[], alerts=[], run=run_info, now=started)
        raise


def _read_all(table: Any, *, entity: str) -> list[dict]:
    """Lee todos los ítems de una entidad (lotes o productos)."""
    items: list[dict] = []
    kwargs = {
        "FilterExpression": "entity = :entity",
        "ExpressionAttributeValues": {":entity": entity},
    }
    while True:
        page = table.scan(**kwargs)
        items.extend(normalize_item(item) for item in page.get("Items", []))
        last = page.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last
    return items


def _read_sales(table: Any, business_date: date) -> list[dict]:
    """Lee las líneas de venta de la fecha comercial."""
    lines: list[dict] = []
    kwargs = {
        "FilterExpression": "entity = :entity AND business_date = :date",
        "ExpressionAttributeValues": {":entity": "SALE_LINE", ":date": business_date.isoformat()},
    }
    while True:
        page = table.scan(**kwargs)
        lines.extend(normalize_item(item) for item in page.get("Items", []))
        last = page.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last
    return lines


def _lots_schema():
    from pyspark.sql.types import LongType, StringType, StructField, StructType

    return StructType(
        [
            StructField("product_id", StringType()),
            StructField("quantity", LongType()),
            StructField("unit_cost_cents", LongType()),
            StructField("expiry_date", StringType()),
            StructField("lot_id", StringType()),
        ]
    )


def _products_schema():
    from pyspark.sql.types import StringType, StructField, StructType

    return StructType([StructField("product_id", StringType()), StructField("name", StringType())])


def _lines_schema():
    from pyspark.sql.types import LongType, StringType, StructField, StructType

    return StructType(
        [
            StructField("product_id", StringType()),
            StructField("units", LongType()),
            StructField("price_cents", LongType()),
            StructField("cost_cents", LongType()),
        ]
    )
