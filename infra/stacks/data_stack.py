"""Stack de datos: DynamoDB y buckets S3.

Es el primer incremento de infraestructura y el único que no depende de código de
aplicación: la tabla donde vive el estado transaccional y los dos buckets del data
lake. Se separa en su propio stack porque los datos sobreviven a los despliegues de
la API y del batch.

Convención: todos los nombres empiezan con `kiosco-`/`Kiosco` porque la política IAM
de los desarrolladores solo permite crear y pasar roles con ese prefijo.
"""

from __future__ import annotations

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_s3 as s3
from constructs import Construct


class KioscoDataStack(Stack):
    """Tabla única de DynamoDB y buckets del data lake."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs: object) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Tabla única: el diseño de claves está en docs/data-model.md.
        # Los GSIs se declaran explícitamente porque cada uno responde a un patrón
        # de acceso concreto (escaneo, vencimientos, cola de alertas, personal).
        self.table = dynamodb.Table(
            self,
            "Table",
            table_name="kiosco",
            partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="sk", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=True
            ),
            # En un hackathon conviene poder borrar todo con `cdk destroy`.
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.table.add_global_secondary_index(
            index_name="barcode-index",
            partition_key=dynamodb.Attribute(name="gsi1pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="gsi1sk", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.INCLUDE,
            non_key_attributes=["product_id", "name", "sale_price_cents"],
        )
        self.table.add_global_secondary_index(
            index_name="expiry-index",
            partition_key=dynamodb.Attribute(name="gsi2pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="gsi2sk", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.KEYS_ONLY,
        )
        self.table.add_global_secondary_index(
            index_name="status-index",
            partition_key=dynamodb.Attribute(name="gsi3pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="gsi3sk", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.KEYS_ONLY,
        )
        self.table.add_global_secondary_index(
            index_name="role-index",
            partition_key=dynamodb.Attribute(name="gsi4pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="gsi4sk", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.KEYS_ONLY,
        )

        # Bucket del data lake: recibe Parquet del batch y lo consulta Athena.
        self.lake_bucket = s3.Bucket(
            self,
            "Lake",
            bucket_name=f"kiosco-lake-{self.account}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=False,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
            lifecycle_rules=[
                # El lake es analítico: los artefactos viejos se archivan, no se pierden.
                s3.LifecycleRule(
                    id="archive-after-90-days",
                    enabled=True,
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(90),
                        )
                    ],
                )
            ],
        )

        # Bucket de estáticos: HTML, CSS, JS e imágenes del frontend.
        self.static_bucket = s3.Bucket(
            self,
            "Static",
            bucket_name=f"kiosco-static-{self.account}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        CfnOutput(self, "TableName", value=self.table.table_name)
        CfnOutput(self, "LakeBucket", value=self.lake_bucket.bucket_name)
        CfnOutput(self, "StaticBucket", value=self.static_bucket.bucket_name)
