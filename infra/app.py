"""Infraestructura como código del proyecto (AWS CDK v2 en Python).

Punto de entrada de CDK. Los stacks se separan por ciclo de vida:

- `KioscoData`: DynamoDB y buckets S3 (persistente).
- `KioscoApi`: Lambda + API Gateway (cambia con el código).
- `KioscoBatch`: Glue, Step Functions, Scheduler, Athena (cambia con las reglas).

Convención de nombres: todo recurso empieza con `kiosco-` o `Kiosco`, porque la
política IAM de los desarrolladores solo permite crear y pasar roles con ese prefijo
(ver docs/quality/security.md).
"""

from __future__ import annotations

import os

import aws_cdk as cdk
from stacks.api_stack import KioscoApiStack
from stacks.data_stack import KioscoDataStack

app = cdk.App()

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
    description="API HTTP (Flask + Mangum) para inventario y ventas",
)

# TODO(new-ai-project): KioscoBatch (Glue job, Step Functions, Scheduler, Athena).
# Ver docs/batch-pipeline.md y specs/features/005-batch-lake/spec.md.

app.synth()
