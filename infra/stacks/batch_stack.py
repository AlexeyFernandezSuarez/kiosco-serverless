"""Stack del batch: Glue (PySpark), Step Functions, Scheduler y Athena.

Es el reemplazo del módulo COBOL y del intercambio de ficheros planos:

    Scheduler 03:00 (ART) → Step Functions → Glue PySpark → Parquet en S3 → Athena

El script y el paquete viajan como assets de CDK: `build/pipelines.zip` (módulos) y
`pipelines/entry.py` (script de entrada). El job escribe una partición `dt=` por día,
así que repetir una fecha reescribe solo esa carpeta.
"""

from __future__ import annotations

from pathlib import Path

import aws_cdk as cdk
from aws_cdk import (
    CfnOutput,
    Duration,
    Stack,
)
from aws_cdk import (
    aws_athena as athena,
)
from aws_cdk import (
    aws_glue as glue,
)
from aws_cdk import (
    aws_iam as iam,
)
from aws_cdk import (
    aws_s3_assets as s3assets,
)
from aws_cdk import (
    aws_scheduler as scheduler,
)
from aws_cdk import (
    aws_scheduler_targets as scheduler_targets,
)
from aws_cdk import (
    aws_stepfunctions as sfn,
)
from aws_cdk import (
    aws_stepfunctions_tasks as sfn_tasks,
)
from constructs import Construct
from stacks.data_stack import KioscoDataStack

ROOT = Path(__file__).resolve().parent.parent.parent
ZIP_PATH = ROOT / "build" / "pipelines.zip"
ENTRY_PATH = ROOT / "pipelines" / "entry.py"

PARQUET_INPUT = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
PARQUET_OUTPUT = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
PARQUET_SERDE = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"


class KioscoBatchStack(Stack):
    """Job nocturno, orquestación y catálogo para consultar el lake."""

    def __init__(
        self, scope: Construct, construct_id: str, *, data: KioscoDataStack, **kwargs: object
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        if not ZIP_PATH.exists():
            raise FileNotFoundError(
                "Falta build/pipelines.zip. Ejecutá `python scripts/build_pipelines.py` antes de sintetizar."
            )

        # --- Rol de Glue: lake para Parquet y tabla para los resultados ---
        glue_role = iam.Role(
            self,
            "GlueRole",
            assumed_by=iam.ServicePrincipal("glue.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSGlueServiceRole")
            ],
            description="Rol del job nocturno: S3 del lake y DynamoDB del kiosco",
        )
        data.lake_bucket.grant_read_write(glue_role)
        data.table.grant_read_write_data(glue_role)

        # --- Código: paquete como zip + script de entrada ---
        package = s3assets.Asset(self, "PipelinesPackage", path=str(ZIP_PATH))
        entry = s3assets.Asset(self, "GlueEntry", path=str(ENTRY_PATH))
        package.grant_read(glue_role)
        entry.grant_read(glue_role)

        job = glue.CfnJob(
            self,
            "NightlyJob",
            name="kiosco-nightly",
            role=glue_role.role_arn,
            command=glue.CfnJob.JobCommandProperty(
                name="glueetl",
                script_location=entry.s3_object_url,
                python_version="3",
            ),
            glue_version="4.0",
            worker_type="G.1X",
            number_of_workers=2,
            timeout=30,
            execution_property=glue.CfnJob.ExecutionPropertyProperty(max_concurrent_runs=1),
            default_arguments={
                "--TABLE_NAME": data.table.table_name,
                "--LAKE_BUCKET": data.lake_bucket.bucket_name,
                "--WINDOW_DAYS": "7",
                "--extra-py-files": package.s3_object_url,
                "--enable-metrics": "true",
                "--enable-continuous-cloudwatch-log": "true",
            },
            description="Costos promedio, ventas del día y vencimientos (reemplaza al COBOL)",
        )

        # --- Orquestación: un paso, con reintentos ---
        run_job = sfn_tasks.GlueStartJobRun(
            self,
            "RunNightly",
            glue_job_name=job.name or "kiosco-nightly",
            integration_pattern=sfn.IntegrationPattern.RUN_JOB,
            comment="Ejecuta el job nocturno y espera el resultado",
        )
        run_job.add_retry(
            errors=["Glue.ConcurrentRunsExceededException", "States.TaskFailed"],
            interval=Duration.minutes(2),
            max_attempts=2,
            backoff_rate=2,
        )

        state_machine = sfn.StateMachine(
            self,
            "NightlyStateMachine",
            state_machine_name="kiosco-nightly",
            definition_body=sfn.DefinitionBody.from_chainable(run_job),
            timeout=Duration.minutes(60),
        )
        state_machine.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "glue:StartJobRun",
                    "glue:GetJobRun",
                    "glue:GetJobRuns",
                    "glue:BatchStopJobRun",
                ],
                resources=[f"arn:aws:glue:{self.region}:{self.account}:job/{job.name}"],
            )
        )

        scheduler.Schedule(
            self,
            "NightlySchedule",
            schedule=scheduler.ScheduleExpression.expression(
                "cron(0 3 * * ? *)", cdk.TimeZone.AMERICA_ARGENTINA_BUENOS_AIRES
            ),
            description="Batch nocturno del kiosco a las 03:00 hora de Argentina",
            target=scheduler_targets.StepFunctionsStartExecution(state_machine),
        )

        # --- Catálogo y Athena: consultar el lake sin crawler ---
        database = glue.CfnDatabase(
            self,
            "LakeDatabase",
            catalog_id=self.account,
            database_input=glue.CfnDatabase.DatabaseInputProperty(
                name="kiosco_lake", description="Tablas Parquet del data lake del kiosco"
            ),
        )

        for name, columns in (
            (
                "costs",
                [
                    ("product_id", "string"),
                    ("avg_cost_cents", "bigint"),
                    ("total_units", "bigint"),
                    ("zero_cost", "boolean"),
                ],
            ),
            (
                "sales",
                [
                    ("product_id", "string"),
                    ("units", "bigint"),
                    ("revenue_cents", "bigint"),
                    ("cost_cents", "bigint"),
                    ("margin_cents", "bigint"),
                ],
            ),
            (
                "expiry",
                [
                    ("lot_id", "string"),
                    ("product_id", "string"),
                    ("product_name", "string"),
                    ("expiry_date", "string"),
                    ("quantity", "bigint"),
                ],
            ),
        ):
            glue.CfnTable(
                self,
                f"Table-{name}",
                catalog_id=self.account,
                database_name=database.ref,
                table_input=glue.CfnTable.TableInputProperty(
                    name=name,
                    table_type="EXTERNAL_TABLE",
                    # `dt` es la partición: sin declararla acá, Athena no resuelve la
                    # columna aunque la proyección esté configurada.
                    partition_keys=[glue.CfnTable.ColumnProperty(name="dt", type="string")],
                    parameters={
                        "classification": "parquet",
                        # Proyección de particiones: Athena "ve" cada dt sin crawler ni
                        # MSCK REPAIR. Se resuelve en la consulta, no en el catálogo.
                        "projection.enabled": "true",
                        "projection.dt.type": "date",
                        "projection.dt.range": "2026-01-01,NOW",
                        "projection.dt.format": "yyyy-MM-dd",
                        "storage.location.template": (
                            f"s3://{data.lake_bucket.bucket_name}/{name}/dt=${{dt}}/"
                        ),
                    },
                    storage_descriptor=glue.CfnTable.StorageDescriptorProperty(
                        columns=[
                            glue.CfnTable.ColumnProperty(name=column, type=column_type)
                            for column, column_type in columns
                        ],
                        location=f"s3://{data.lake_bucket.bucket_name}/{name}/",
                        input_format=PARQUET_INPUT,
                        output_format=PARQUET_OUTPUT,
                        serde_info=glue.CfnTable.SerdeInfoProperty(
                            serialization_library=PARQUET_SERDE
                        ),
                    ),
                ),
            )

        athena.CfnWorkGroup(
            self,
            "WorkGroup",
            name="kiosco",
            description="Consultas de reporte sobre el data lake",
            work_group_configuration=athena.CfnWorkGroup.WorkGroupConfigurationProperty(
                enforce_work_group_configuration=False,
                result_configuration=athena.CfnWorkGroup.ResultConfigurationProperty(
                    output_location=f"s3://{data.lake_bucket.bucket_name}/athena-results/"
                ),
            ),
        )

        CfnOutput(self, "GlueJobName", value=job.name or "kiosco-nightly")
        CfnOutput(self, "StateMachineArn", value=state_machine.state_machine_arn)
        CfnOutput(self, "DatabaseName", value="kiosco_lake")
        CfnOutput(self, "AthenaWorkGroup", value="kiosco")
