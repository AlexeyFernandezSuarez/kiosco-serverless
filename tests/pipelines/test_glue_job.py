"""Pruebas del punto de entrada del job de Glue (spec 005).

Se prueba sin Spark ni AWS reales que los argumentos `--CLAVE valor` se lean bien,
que la fecha de negocio por defecto se calcule en hora de Argentina (la corrida de
madrugada debe cerrar el día comercial anterior si el reloj todavía está en UTC del
día siguiente) y que el flujo llame a `run` con los parámetros correctos.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from pipelines import glue_job
from pipelines.job import RunResult


class FakeSparkContext:
    """Contexto mínimo para registrar el nivel de log."""

    def __init__(self) -> None:
        self.log_level = ""

    def setLogLevel(self, level: str) -> None:
        self.log_level = level


class FakeSpark:
    """Sesión de Spark falsa que registra si se detuvo."""

    def __init__(self) -> None:
        self.sparkContext = FakeSparkContext()
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True


class FakeBuilder:
    """Builder de Spark que conserva el nombre de la app y la sesión creada."""

    def __init__(self) -> None:
        self.app_name = ""
        self.spark: FakeSpark | None = None

    def appName(self, name: str) -> FakeBuilder:
        self.app_name = name
        return self

    def getOrCreate(self) -> FakeSpark:
        self.spark = FakeSpark()
        return self.spark


class FakeSparkSession:
    """Reemplazo de `SparkSession` con un builder inspeccionable."""

    def __init__(self) -> None:
        self.builder = FakeBuilder()


class FakeTable:
    """Tabla de DynamoDB falsa: solo se verifica qué nombre se pidió."""

    def __init__(self, name: str) -> None:
        self.name = name


class FixedDateTime(datetime):
    """Reloj fijo: 2026-12-15 01:30 UTC es 2026-12-14 22:30 en Argentina."""

    @classmethod
    def now(cls, tz=None):
        instant = datetime(2026, 12, 15, 1, 30, tzinfo=timezone.utc)
        if tz is None:
            return instant.replace(tzinfo=None)
        return instant.astimezone(tz)


class ExplodingDateTime(datetime):
    """Reloj que falla si se consulta: con BUSINESS_DATE explícito no debe usarse."""

    @classmethod
    def now(cls, tz=None):
        raise AssertionError("No se debe leer el reloj cuando viene --BUSINESS_DATE")


def _preparar_main(monkeypatch, *, fecha_clase=FixedDateTime):
    """Instala dobles de Spark, boto3 y `run` y devuelve lo capturado."""
    spark_session = FakeSparkSession()
    capturado: dict = {}

    def fake_run(spark, *, table, lake_bucket, business_date, window_days):
        capturado.update(
            {
                "spark": spark,
                "table": table,
                "lake_bucket": lake_bucket,
                "business_date": business_date,
                "window_days": window_days,
            }
        )
        return RunResult(
            business_date=business_date.isoformat(),
            status="SUCCESS",
            rows={"costs": 2, "sales": 1, "expiry": 1},
            alerts_created=3,
        )

    monkeypatch.setattr(glue_job, "SparkSession", spark_session)
    monkeypatch.setattr(glue_job, "datetime", fecha_clase)
    monkeypatch.setattr(
        glue_job,
        "boto3",
        SimpleNamespace(resource=lambda service: SimpleNamespace(Table=FakeTable)),
    )
    monkeypatch.setattr(glue_job, "run", fake_run)
    return spark_session, capturado


def test_args_lee_pares_clave_valor() -> None:
    assert glue_job._args(
        ["--TABLE_NAME", "kiosco", "--LAKE_BUCKET", "lake", "--WINDOW_DAYS", "7"]
    ) == {"TABLE_NAME": "kiosco", "LAKE_BUCKET": "lake", "WINDOW_DAYS": "7"}


def test_args_ignora_tokens_sueltos_y_claves_sin_valor() -> None:
    assert glue_job._args(["suelto", "--LAKE_BUCKET", "lake", "--SOLO_CLAVE"]) == {
        "LAKE_BUCKET": "lake"
    }


def test_sin_lake_bucket_falla_antes_de_crear_spark() -> None:
    with pytest.raises(SystemExit, match="LAKE_BUCKET"):
        glue_job.main(["--TABLE_NAME", "kiosco"])


def test_main_usa_los_valores_por_defecto_de_madrugada(monkeypatch, capsys) -> None:
    spark_session, capturado = _preparar_main(monkeypatch)

    codigo = glue_job.main(["--LAKE_BUCKET", "lake-prueba"])

    assert codigo == 0
    assert capturado["table"].name == "kiosco"
    assert capturado["lake_bucket"] == "lake-prueba"
    assert capturado["window_days"] == 7
    # El reloj UTC ya marca 15/12, pero en Argentina todavía es 14/12 a las 22:30:
    # la corrida de madrugada debe cerrar el día comercial 2026-12-14.
    assert capturado["business_date"] == date(2026, 12, 14)
    assert spark_session.builder.app_name == "kiosco-batch-2026-12-14"
    assert spark_session.builder.spark is capturado["spark"]
    assert spark_session.builder.spark.stopped is True
    assert spark_session.builder.spark.sparkContext.log_level == "WARN"
    salida = json.loads(capsys.readouterr().out.strip())
    assert salida == {
        "status": "SUCCESS",
        "rows": {"costs": 2, "sales": 1, "expiry": 1},
        "alerts": 3,
    }


def test_main_respeta_business_date_explicito_y_argumentos(monkeypatch, capsys) -> None:
    spark_session, capturado = _preparar_main(monkeypatch, fecha_clase=ExplodingDateTime)

    codigo = glue_job.main(
        [
            "--TABLE_NAME",
            "kiosco-otro",
            "--LAKE_BUCKET",
            "lake-otro",
            "--WINDOW_DAYS",
            "1",
            "--BUSINESS_DATE",
            "2026-12-10",
        ]
    )

    assert codigo == 0
    assert capturado["table"].name == "kiosco-otro"
    assert capturado["lake_bucket"] == "lake-otro"
    assert capturado["window_days"] == 1
    assert capturado["business_date"] == date(2026, 12, 10)
    assert spark_session.builder.app_name == "kiosco-batch-2026-12-10"
    assert spark_session.builder.spark.stopped is True
    assert json.loads(capsys.readouterr().out.strip())["status"] == "SUCCESS"


def test_fecha_de_madrugada_cruza_la_medianoche_de_utc_sin_cambiar_el_dia_comercial(
    monkeypatch,
) -> None:
    """A las 03:00 ART (06:00 UTC) la fecha comercial es la del mismo día argentino."""
    instante = datetime(2026, 12, 15, 6, 0, tzinfo=timezone.utc)

    def now_fijo(cls, tz=None):
        return instante.astimezone(tz) if tz is not None else instante.replace(tzinfo=None)

    Fixed = type("Fixed", (datetime,), {"now": classmethod(now_fijo)})
    _, capturado = _preparar_main(monkeypatch, fecha_clase=Fixed)

    assert glue_job.main(["--LAKE_BUCKET", "lake-prueba"]) == 0
    assert capturado["business_date"] == date(2026, 12, 15)


def test_huso_de_negocio_es_utc_menos_tres() -> None:
    assert glue_job.BUSINESS_TZ == timezone(timedelta(hours=-3))
