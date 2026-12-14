"""Ejecuta el batch en local con PySpark y DynamoDB real (o un JSON de ejemplo).

Uso:
    python pipelines/run_local.py --date 2026-12-14 --lake data/local
    python pipelines/run_local.py --date 2026-12-14 --lake data/local --table kiosco

Requiere credenciales de AWS válidas y Java (PySpark). Escribe Parquet en `--lake`
(local o `s3a://bucket`) y actualiza DynamoDB, exactamente igual que en Glue.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import boto3  # noqa: E402
from pyspark.sql import SparkSession  # noqa: E402

from pipelines.job import run  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Corre el batch nocturno en local.")
    parser.add_argument("--date", required=True, help="Fecha comercial YYYY-MM-DD.")
    parser.add_argument("--lake", default="data/local", help="Prefijo destino (local o s3a://).")
    parser.add_argument("--table", default="kiosco", help="Tabla de DynamoDB.")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--window-days", type=int, default=7)
    args = parser.parse_args()

    # En Windows, Spark lanza el worker con `python` del sistema: se le indica el
    # intérprete actual para que use el mismo entorno (con sus dependencias).
    import os

    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

    spark = (
        SparkSession.builder.master("local[2]")
        .appName("kiosco-batch-local")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    table = boto3.resource("dynamodb", region_name=args.region).Table(args.table)
    result = run(
        spark,
        table=table,
        lake_bucket="local",
        business_date=date.fromisoformat(args.date),
        window_days=args.window_days,
        lake_uri=args.lake,
    )
    print(f"estado={result.status} filas={result.rows} alertas={result.alerts_created}")
    spark.stop()
    return 0 if result.status == "SUCCESS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
