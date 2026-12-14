"""Punto de entrada del job de AWS Glue.

Glue ejecuta este archivo con argumentos `--CLAVE valor`. Se leen a mano (sin
`awsglue.utils`) para poder correr el mismo script en local con PySpark y para no
depender de librerías que solo existen dentro de Glue.

Argumentos:
    --TABLE_NAME      tabla de DynamoDB (por defecto `kiosco`)
    --LAKE_BUCKET     bucket del data lake
    --BUSINESS_DATE   fecha de la corrida `YYYY-MM-DD` (opcional: por defecto hoy en ART)
    --WINDOW_DAYS     ventana de vencimientos (por defecto 7)
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone

import boto3
from pyspark.sql import SparkSession

from pipelines.job import run

# Argentina no aplica horario de verano desde 2009: huso fijo UTC-3.
BUSINESS_TZ = timezone(timedelta(hours=-3))


def _args(argv: list[str]) -> dict[str, str]:
    """Convierte `--CLAVE valor` en un diccionario."""
    args: dict[str, str] = {}
    for index, token in enumerate(argv):
        if token.startswith("--") and index + 1 < len(argv):
            args[token[2:]] = argv[index + 1]
    return args


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el batch y devuelve el código de salida."""
    args = _args(argv if argv is not None else sys.argv[1:])

    raw_date = args.get("BUSINESS_DATE") or ""
    business_date = date.fromisoformat(raw_date) if raw_date else datetime.now(BUSINESS_TZ).date()
    table_name = args.get("TABLE_NAME", "kiosco")
    lake_bucket = args.get("LAKE_BUCKET", "")
    window_days = int(args.get("WINDOW_DAYS", "7"))
    if not lake_bucket:
        raise SystemExit("Falta --LAKE_BUCKET")

    spark = SparkSession.builder.appName(f"kiosco-batch-{business_date.isoformat()}").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    table = boto3.resource("dynamodb").Table(table_name)

    result = run(
        spark,
        table=table,
        lake_bucket=lake_bucket,
        business_date=business_date,
        window_days=window_days,
    )
    print(
        json.dumps({"status": result.status, "rows": result.rows, "alerts": result.alerts_created})
    )
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
