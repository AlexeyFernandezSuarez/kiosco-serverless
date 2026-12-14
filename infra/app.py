"""Infraestructura como código del proyecto (AWS CDK v2 en Python).

Punto de entrada de CDK. Los stacks se separan por ciclo de vida:

- `KioscoData`: DynamoDB y buckets S3 (persistente).
- `KioscoApi`: Lambda + API Gateway + CloudFront (cambia con el código).
- `KioscoInventory`: Grupo de Recursos que reúne todo por etiqueta.
- `KioscoBatch`: Glue, Step Functions, Scheduler, Athena (pendiente).

Todas las etiquetas se aplican una sola vez, en la raíz: así cualquier recurso nuevo
entra al Grupo de Recursos sin que nadie tenga que acordarse de etiquetarlo.

Convención de nombres: todo recurso empieza con `kiosco-` o `Kiosco`, porque la
política IAM de los desarrolladores solo permite crear y pasar roles con ese prefijo
(ver docs/quality/security.md).
"""

from __future__ import annotations

import os

import aws_cdk as cdk
from stacks.api_stack import KioscoApiStack
from stacks.batch_stack import KioscoBatchStack
from stacks.data_stack import KioscoDataStack
from stacks.inventory_stack import KioscoInventoryStack

app = cdk.App()

# Etiquetas del proyecto: son la base del Grupo de Recursos y del control de costos.
# `project` no se traduce: es la clave que consulta el grupo.
cdk.Tags.of(app).add("project", "kiosco-serverless")
cdk.Tags.of(app).add("environment", "demo")
cdk.Tags.of(app).add("owner", "alexey")

environment = cdk.Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
    region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1"),
)

data_stack = KioscoDataStack(
    app,
    "KioscoData",
    env=environment,
    description="DynamoDB (tabla única + GSIs) y buckets del data lake",
)

KioscoApiStack(
    app,
    "KioscoApi",
    data=data_stack,
    env=environment,
    description="API HTTP (Flask + Mangum) y CloudFront para inventario y ventas",
)

KioscoBatchStack(
    app,
    "KioscoBatch",
    data=data_stack,
    env=environment,
    description="Glue + Step Functions + Scheduler + Athena: batch nocturno y lake",
)

KioscoInventoryStack(
    app,
    "KioscoInventory",
    env=environment,
    description="Grupo de Recursos con todos los recursos etiquetados del proyecto",
)

# TODO(new-ai-project): KioscoBatch (Glue job, Step Functions, Scheduler, Athena).
# Ver docs/batch-pipeline.md y specs/features/005-batch-lake/spec.md.

app.synth()
