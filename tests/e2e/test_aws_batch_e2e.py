"""Pruebas end-to-end del batch nocturno contra AWS real (spec 005).

Estas pruebas usan **boto3 de verdad** contra la cuenta desplegada para verificar
la cadena completa de la madrugada:

    Scheduler 03:00 ART → Step Functions → Glue PySpark → Parquet en S3 → Athena

Además siembran un producto, un lote por vencer y una venta con identificadores
únicos, fuerzan una ejecución real de la máquina de estados y comprueban que:

- el job de Glue termine `SUCCEEDED` con la configuración esperada;
- DynamoDB reciba el costo promedio, la alerta idempotente y el registro de corrida;
- S3 tenga las tres particiones `dt=<fecha>` con Parquet no vacío;
- Athena lea las tablas y sus resultados coincidan con DynamoDB (sin duplicados).

Son lentas (Glue tarda ~1–3 minutos), crean datos efímeros y requieren credenciales
de AWS; por eso están marcadas `e2e_aws` y solo corren con `KIOSCO_AWS_E2E=1`:

    KIOSCO_AWS_E2E=1 pytest tests/e2e -q

Al terminar, el fixture borra el producto, lote, venta y alerta sembrados. El
registro histórico `BATCH#<fecha>` se conserva, igual que las particiones Parquet
(la próxima corrida de esa fecha las reescribe de forma idempotente).
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace
from uuid import uuid4

import boto3
import pytest

REGION = os.environ.get("KIOSCO_AWS_REGION", "us-east-1")
TABLE_NAME = os.environ.get("KIOSCO_TABLE", "kiosco")
LAKE_BUCKET = os.environ.get("KIOSCO_LAKE_BUCKET", "kiosco-lake-123536463822")
GLUE_JOB = os.environ.get("KIOSCO_GLUE_JOB", "kiosco-nightly")
STATE_MACHINE = os.environ.get("KIOSCO_STATE_MACHINE", "kiosco-nightly")
ATHENA_WORKGROUP = os.environ.get("KIOSCO_ATHENA_WORKGROUP", "kiosco")
ATHENA_DATABASE = os.environ.get("KIOSCO_ATHENA_DATABASE", "kiosco_lake")

# Argentina no tiene horario de verano: huso fijo UTC-3 (igual que glue_job.py).
ART = timezone(timedelta(hours=-3))
TIMEOUT_EJECUCION = 360
TIMEOUT_ATHENA = 180

pytestmark = pytest.mark.e2e_aws


@dataclass
class AwsClients:
    """Clientes y tabla de DynamoDB armados una sola vez por módulo."""

    session: boto3.Session
    sfn: object
    glue: object
    s3: object
    scheduler: object
    athena: object
    table: object


@pytest.fixture(scope="module")
def aws() -> AwsClients:
    """Crea los clientes boto3 con la sesión/credenciales del entorno."""
    session = boto3.Session(region_name=REGION)
    return AwsClients(
        session=session,
        sfn=session.client("stepfunctions"),
        glue=session.client("glue"),
        s3=session.client("s3"),
        scheduler=session.client("scheduler"),
        athena=session.client("athena"),
        table=session.resource("dynamodb").Table(TABLE_NAME),
    )


def _maquina_de_estados(aws: AwsClients) -> dict:
    """Busca la máquina de estados del batch por nombre."""
    for maquina in aws.sfn.list_state_machines()["stateMachines"]:
        if maquina["name"] == STATE_MACHINE:
            return maquina
    pytest.fail(f"No existe la máquina de estados {STATE_MACHINE!r} en {REGION}.")


def _scan_completo(table, **kwargs) -> list[dict]:
    """Pagina un `scan` de DynamoDB hasta traer todos los ítems."""
    items: list[dict] = []
    while True:
        pagina = table.scan(**kwargs)
        items.extend(pagina.get("Items", []))
        if "LastEvaluatedKey" not in pagina:
            return items
        kwargs["ExclusiveStartKey"] = pagina["LastEvaluatedKey"]


def _esperar_ejecucion(aws: AwsClients, arn: str) -> dict:
    """Espera a que la ejecución de Step Functions termine y devuelve su detalle."""
    limite = time.monotonic() + TIMEOUT_EJECUCION
    while time.monotonic() < limite:
        detalle = aws.sfn.describe_execution(executionArn=arn)
        if detalle["status"] in {"SUCCEEDED", "FAILED", "TIMED_OUT", "ABORTED"}:
            return detalle
        time.sleep(5)
    pytest.fail(f"La ejecución {arn} no terminó en {TIMEOUT_EJECUCION} s.")


def _consulta_athena(aws: AwsClients, sql: str) -> list[dict[str, str]]:
    """Ejecuta una consulta en Athena y devuelve las filas como diccionarios."""
    inicio = aws.athena.start_query_execution(
        QueryString=sql,
        QueryExecutionContext={"Database": ATHENA_DATABASE},
        WorkGroup=ATHENA_WORKGROUP,
    )
    query_id = inicio["QueryExecutionId"]
    limite = time.monotonic() + TIMEOUT_ATHENA
    while time.monotonic() < limite:
        ejecucion = aws.athena.get_query_execution(QueryExecutionId=query_id)["QueryExecution"]
        estado = ejecucion["Status"]
        if estado["State"] == "SUCCEEDED":
            break
        if estado["State"] in {"FAILED", "CANCELLED"}:
            pytest.fail(
                f"La consulta de Athena falló ({estado.get('StateChangeReason', 'sin motivo')}): {sql}"
            )
        time.sleep(1)
    else:
        pytest.fail(f"La consulta de Athena no terminó en {TIMEOUT_ATHENA} s: {sql}")

    filas: list[list[str]] = []
    kwargs: dict = {"QueryExecutionId": query_id}
    while True:
        pagina = aws.athena.get_query_results(**kwargs)
        for fila in pagina["ResultSet"]["Rows"]:
            filas.append([columna.get("VarCharValue", "") for columna in fila["Data"]])
        if "NextToken" not in pagina:
            break
        kwargs["NextToken"] = pagina["NextToken"]

    encabezado, *datos = filas
    return [dict(zip(encabezado, fila, strict=False)) for fila in datos]


def test_scheduler_dispara_step_functions_a_las_03_art(aws: AwsClients) -> None:
    schedules = aws.scheduler.list_schedules()["Schedules"]
    resumen = next(
        (s for s in schedules if s["Name"].startswith("KioscoBatch-NightlySchedule")), None
    )
    assert resumen is not None, "No está el schedule nocturno del batch"
    detalle = aws.scheduler.get_schedule(Name=resumen["Name"])
    maquina = _maquina_de_estados(aws)

    assert detalle["State"] == "ENABLED"
    assert detalle["ScheduleExpression"] == "cron(0 3 * * ? *)"
    assert detalle["ScheduleExpressionTimezone"] == "America/Argentina/Buenos_Aires"
    assert detalle["FlexibleTimeWindow"]["Mode"] == "OFF"
    assert detalle["Target"]["Arn"] == maquina["stateMachineArn"]


def test_step_functions_y_glue_estan_configurados_para_la_madrugada(aws: AwsClients) -> None:
    maquina = _maquina_de_estados(aws)
    descripcion = aws.sfn.describe_state_machine(stateMachineArn=maquina["stateMachineArn"])
    assert descripcion["status"] == "ACTIVE"
    assert descripcion["type"] == "STANDARD"
    assert "glue:startJobRun.sync" in descripcion["definition"]
    assert GLUE_JOB in descripcion["definition"]

    job = aws.glue.get_job(JobName=GLUE_JOB)["Job"]
    assert job["Command"]["Name"] == "glueetl"
    assert job["Command"]["PythonVersion"] == "3"
    assert job["Command"]["ScriptLocation"].startswith("s3://")
    assert job["GlueVersion"] == "4.0"
    assert job["WorkerType"] == "G.1X"
    assert job["NumberOfWorkers"] == 2
    assert job["Timeout"] == 30
    assert job["ExecutionProperty"]["MaxConcurrentRuns"] == 1
    argumentos = job["DefaultArguments"]
    assert argumentos["--TABLE_NAME"] == TABLE_NAME
    assert argumentos["--LAKE_BUCKET"] == LAKE_BUCKET
    assert argumentos["--WINDOW_DAYS"] == "7"
    assert argumentos["--enable-metrics"] == "true"
    assert argumentos["--enable-continuous-cloudwatch-log"] == "true"
    assert argumentos["--extra-py-files"].startswith("s3://")
    assert argumentos["--extra-py-files"].endswith(".zip")


def test_catalogo_glue_y_athena_estan_listos_para_consultar(aws: AwsClients) -> None:
    tablas = {
        tabla["Name"]: tabla
        for tabla in aws.glue.get_tables(DatabaseName=ATHENA_DATABASE)["TableList"]
    }
    columnas_esperadas = {
        "costs": {
            "product_id": "string",
            "avg_cost_cents": "bigint",
            "total_units": "bigint",
            "zero_cost": "boolean",
        },
        "sales": {
            "product_id": "string",
            "units": "bigint",
            "revenue_cents": "bigint",
            "cost_cents": "bigint",
            "margin_cents": "bigint",
        },
        "expiry": {
            "lot_id": "string",
            "product_id": "string",
            "product_name": "string",
            "expiry_date": "string",
            "quantity": "bigint",
        },
    }
    for nombre, columnas in columnas_esperadas.items():
        assert nombre in tablas
        tabla = tablas[nombre]
        reales = {
            columna["Name"]: columna["Type"] for columna in tabla["StorageDescriptor"]["Columns"]
        }
        assert reales == columnas
        assert tabla["PartitionKeys"] == [{"Name": "dt", "Type": "string"}]
        parametros = tabla["Parameters"]
        assert parametros["classification"] == "parquet"
        assert parametros["projection.enabled"] == "true"
        assert parametros["projection.dt.type"] == "date"
        assert parametros["storage.location.template"] == (
            f"s3://{LAKE_BUCKET}/{nombre}/dt=${{dt}}/"
        )

    work_group = aws.athena.get_work_group(WorkGroup=ATHENA_WORKGROUP)["WorkGroup"]
    assert work_group["State"] == "ENABLED"
    assert work_group["Configuration"]["ResultConfiguration"]["OutputLocation"] == (
        f"s3://{LAKE_BUCKET}/athena-results/"
    )


@pytest.fixture(scope="module")
def batch_forzado(aws: AwsClients):
    """Siembra datos, fuerza una corrida real del batch y limpia al terminar."""
    stamp = time.strftime("%Y%m%d%H%M%S", time.gmtime()) + uuid4().hex[:4]
    product_id = f"prd_e2e_batch_{stamp}"
    lot_id = f"lot_e2e_batch_{stamp}"
    sale_id = f"sale_e2e_batch_{stamp}"
    business_date = datetime.now(ART).date()
    business_date_iso = business_date.isoformat()
    expiry_date = (business_date + timedelta(days=3)).isoformat()
    product_name = f"Producto E2E Batch {stamp}"

    claves_sembradas = [
        {"pk": f"PRODUCT#{product_id}", "sk": "PROFILE"},
        {"pk": f"PRODUCT#{product_id}", "sk": f"LOT#{expiry_date}#{lot_id}"},
        {"pk": f"SALE#{sale_id}", "sk": f"LINE#{product_id}#{lot_id}"},
        {"pk": f"ALERT#alrt_{lot_id}", "sk": "PROFILE"},
    ]

    aws.table.put_item(
        Item={
            "pk": f"PRODUCT#{product_id}",
            "sk": "PROFILE",
            "entity": "PRODUCT",
            "product_id": product_id,
            "barcode": f"99{stamp[-11:]}",
            "name": product_name,
            "category": "pruebas",
            "sale_price_cents": 150_000,
            "margin_pct": 50,
            "cost_cents": 100_000,
            "avg_cost_cents": 0,
            "product_type": "unidad",
            "brand": "",
            "presentation": "",
            "gsi1pk": f"BARCODE#99{stamp[-11:]}",
            "gsi1sk": f"PRODUCT#{product_id}",
        }
    )
    aws.table.put_item(
        Item={
            "pk": f"PRODUCT#{product_id}",
            "sk": f"LOT#{expiry_date}#{lot_id}",
            "entity": "LOT",
            "product_id": product_id,
            "lot_id": lot_id,
            "quantity": 5,
            "unit_cost_cents": 100_000,
            "expiry_date": expiry_date,
        }
    )
    aws.table.put_item(
        Item={
            "pk": f"SALE#{sale_id}",
            "sk": f"LINE#{product_id}#{lot_id}",
            "entity": "SALE_LINE",
            "sale_id": sale_id,
            "product_id": product_id,
            "lot_id": lot_id,
            "units": 2,
            "price_cents": 150_000,
            "cost_cents": 100_000,
            "business_date": business_date_iso,
        }
    )

    try:
        maquina = _maquina_de_estados(aws)
        nombre_ejecucion = f"pytest-batch-{stamp}"
        inicio = aws.sfn.start_execution(
            stateMachineArn=maquina["stateMachineArn"],
            name=nombre_ejecucion,
            input="{}",
        )
        ejecucion = _esperar_ejecucion(aws, inicio["executionArn"])
        assert ejecucion["status"] == "SUCCEEDED", (
            f"Step Functions terminó {ejecucion['status']}: "
            f"{ejecucion.get('error')} {ejecucion.get('cause')}"
        )

        salida = json.loads(ejecucion["output"])
        assert salida["JobName"] == GLUE_JOB
        assert salida["JobRunState"] == "SUCCEEDED"
        glue_run = aws.glue.get_job_run(JobName=GLUE_JOB, RunId=salida["Id"])["JobRun"]
        assert glue_run["JobRunState"] == "SUCCEEDED"
        assert glue_run["ExecutionTime"] > 0
        fecha_glue = glue_run["StartedOn"].astimezone(ART).date()
        assert fecha_glue == business_date, (
            "La corrida cruzó la medianoche de Argentina entre la siembra y Glue; "
            "repetir la prueba."
        )

        yield SimpleNamespace(
            product_id=product_id,
            product_name=product_name,
            lot_id=lot_id,
            sale_id=sale_id,
            business_date=business_date,
            business_date_iso=business_date_iso,
            expiry_date=expiry_date,
            ejecucion=ejecucion,
            salida=salida,
            glue_run=glue_run,
        )
    finally:
        for clave in claves_sembradas:
            aws.table.delete_item(Key=clave)


def test_batch_forzado_procesa_la_venta_y_genera_alerta(aws: AwsClients, batch_forzado) -> None:
    datos = batch_forzado

    # Resultado del job real de Glue
    assert datos.salida["WorkerType"] == "G.1X"
    assert datos.salida["NumberOfWorkers"] == 2
    assert datos.salida["GlueVersion"] == "4.0"
    assert datos.salida["JobRunState"] == "SUCCEEDED"

    # DynamoDB: costo promedio actualizado en el producto
    producto = aws.table.get_item(Key={"pk": f"PRODUCT#{datos.product_id}", "sk": "PROFILE"})[
        "Item"
    ]
    assert int(producto["avg_cost_cents"]) == 100_000

    # DynamoDB: alerta determinista por lote, abierta y con los datos del vencimiento
    alerta = aws.table.get_item(Key={"pk": f"ALERT#alrt_{datos.lot_id}", "sk": "PROFILE"})["Item"]
    assert alerta["status"] == "OPEN"
    assert alerta["lot_id"] == datos.lot_id
    assert alerta["product_id"] == datos.product_id
    assert alerta["product_name"] == datos.product_name
    assert alerta["expiry_date"] == datos.expiry_date
    assert int(alerta["quantity"]) == 5
    assert alerta["gsi3pk"] == "STATUS#OPEN"

    # DynamoDB: registro de la corrida con estado SUCCESS y la fecha comercial ART
    corridas = aws.table.query(
        KeyConditionExpression="pk = :pk",
        ExpressionAttributeValues={":pk": f"BATCH#{datos.business_date_iso}"},
    )["Items"]
    assert corridas
    ultima = max(corridas, key=lambda item: item["sk"])
    assert ultima["business_date"] == datos.business_date_iso
    assert ultima["status"] == "SUCCESS"
    filas = json.loads(ultima["rows"])
    assert filas["costs"] >= 1
    assert filas["sales"] >= 1
    assert filas["expiry"] >= 1
    assert int(ultima["alerts_created"]) >= 1
    assert ultima["error"] == ""

    # S3: las tres particiones dt= tienen Parquet no vacío y sin temporales de Spark
    for tabla in ("costs", "sales", "expiry"):
        prefijo = f"{tabla}/dt={datos.business_date_iso}/"
        listado = aws.s3.list_objects_v2(Bucket=LAKE_BUCKET, Prefix=prefijo, Delimiter="/")
        parquets = [
            objeto
            for objeto in listado.get("Contents", [])
            if objeto["Key"].endswith(".parquet") and objeto["Size"] > 0
        ]
        assert parquets, f"No hay Parquet en s3://{LAKE_BUCKET}/{prefijo}"
        assert not [
            carpeta
            for carpeta in listado.get("CommonPrefixes", [])
            if "_temporary" in carpeta["Prefix"]
        ]

    # Athena: la venta, el costo y el vencimiento del producto sembrado, exactos
    fecha = datos.business_date_iso
    costo = _consulta_athena(
        aws,
        "SELECT product_id, avg_cost_cents, total_units, zero_cost "
        f"FROM costs WHERE dt = '{fecha}' AND product_id = '{datos.product_id}'",
    )
    assert costo == [
        {
            "product_id": datos.product_id,
            "avg_cost_cents": "100000",
            "total_units": "5",
            "zero_cost": "false",
        }
    ]

    venta = _consulta_athena(
        aws,
        "SELECT units, revenue_cents, cost_cents, margin_cents "
        f"FROM sales WHERE dt = '{fecha}' AND product_id = '{datos.product_id}'",
    )
    assert venta == [
        {
            "units": "2",
            "revenue_cents": "300000",
            "cost_cents": "200000",
            "margin_cents": "100000",
        }
    ]

    vencimiento = _consulta_athena(
        aws,
        "SELECT lot_id, product_name, expiry_date, quantity "
        f"FROM expiry WHERE dt = '{fecha}' AND lot_id = '{datos.lot_id}'",
    )
    assert vencimiento == [
        {
            "lot_id": datos.lot_id,
            "product_name": datos.product_name,
            "expiry_date": datos.expiry_date,
            "quantity": "5",
        }
    ]


def test_athena_coincide_con_dynamodb_sin_duplicar_filas(aws: AwsClients, batch_forzado) -> None:
    datos = batch_forzado
    fecha = datos.business_date
    fecha_iso = datos.business_date_iso

    lineas = _scan_completo(
        aws.table,
        FilterExpression="entity = :entity AND business_date = :date",
        ExpressionAttributeValues={":entity": "SALE_LINE", ":date": fecha_iso},
    )
    unidades = sum(int(linea["units"]) for linea in lineas)
    ingresos = sum(int(linea["units"]) * int(linea["price_cents"]) for linea in lineas)
    costos = sum(int(linea["units"]) * int(linea["cost_cents"]) for linea in lineas)
    ventas_athena = _consulta_athena(
        aws,
        "SELECT COUNT(*) AS filas, COUNT(DISTINCT product_id) AS productos, "
        "COALESCE(SUM(units), 0) AS units, "
        "COALESCE(SUM(revenue_cents), 0) AS revenue_cents, "
        "COALESCE(SUM(cost_cents), 0) AS cost_cents, "
        "COALESCE(SUM(margin_cents), 0) AS margin_cents "
        f"FROM sales WHERE dt = '{fecha_iso}'",
    )
    assert len(ventas_athena) == 1
    fila_ventas = ventas_athena[0]
    assert int(fila_ventas["filas"]) == int(fila_ventas["productos"])
    assert int(fila_ventas["units"]) == unidades
    assert int(fila_ventas["revenue_cents"]) == ingresos
    assert int(fila_ventas["cost_cents"]) == costos
    assert int(fila_ventas["margin_cents"]) == ingresos - costos

    lotes = _scan_completo(
        aws.table,
        FilterExpression="entity = :entity",
        ExpressionAttributeValues={":entity": "LOT"},
    )
    esperados_costos: dict[str, tuple[int, int]] = {}
    agrupados: dict[str, list[int]] = {}
    for lote in lotes:
        cantidad = int(lote["quantity"])
        if cantidad <= 0:
            continue
        agrupados.setdefault(lote["product_id"], [0, 0])
        agrupados[lote["product_id"]][0] += cantidad * int(lote["unit_cost_cents"])
        agrupados[lote["product_id"]][1] += cantidad
    for product_id, (ponderado, unidades_producto) in agrupados.items():
        promedio = int(
            (Decimal(ponderado) / Decimal(unidades_producto)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        esperados_costos[product_id] = (promedio, unidades_producto)

    costos_athena = _consulta_athena(
        aws,
        "SELECT product_id, avg_cost_cents, total_units, zero_cost "
        f"FROM costs WHERE dt = '{fecha_iso}'",
    )
    reales_costos = {
        fila["product_id"]: (
            int(fila["avg_cost_cents"]),
            int(fila["total_units"]),
            fila["zero_cost"] == "true",
        )
        for fila in costos_athena
    }
    assert len(costos_athena) == len(reales_costos), "Hay productos duplicados en costs"
    assert set(reales_costos) == set(esperados_costos)
    for product_id, (promedio, unidades_producto) in esperados_costos.items():
        assert reales_costos[product_id] == (promedio, unidades_producto, promedio == 0)

    limite = (fecha + timedelta(days=7)).isoformat()
    nombres = {
        item["product_id"]: item.get("name", "")
        for item in _scan_completo(
            aws.table,
            FilterExpression="entity = :entity",
            ExpressionAttributeValues={":entity": "PRODUCT"},
        )
    }
    esperados_vencimientos = {
        lote["lot_id"]: (
            lote["product_id"],
            nombres.get(lote["product_id"], ""),
            lote["expiry_date"],
            int(lote["quantity"]),
        )
        for lote in lotes
        if int(lote["quantity"]) > 0 and fecha_iso <= lote["expiry_date"] <= limite
    }
    vencimientos_athena = _consulta_athena(
        aws,
        "SELECT lot_id, product_id, product_name, expiry_date, quantity "
        f"FROM expiry WHERE dt = '{fecha_iso}'",
    )
    reales_vencimientos = {
        fila["lot_id"]: (
            fila["product_id"],
            fila["product_name"],
            fila["expiry_date"],
            int(fila["quantity"]),
        )
        for fila in vencimientos_athena
    }
    assert len(vencimientos_athena) == len(reales_vencimientos), "Hay lotes duplicados en expiry"
    assert reales_vencimientos == esperados_vencimientos
