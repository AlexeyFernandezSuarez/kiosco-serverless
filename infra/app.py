"""Infraestructura como código del proyecto (AWS CDK v2 en Python).

Este archivo es el punto de entrada de CDK. La app se divide en tres stacks para
que cada uno tenga un ciclo de vida distinto: datos (persistente), API (cambia con
el código) y batch (cambia con las reglas analíticas).

Convención de nombres: todos los recursos empiezan con `kiosco-` o `Kiosco` porque
la política IAM de los desarrolladores solo permite crear y pasar roles con ese
prefijo (ver docs/quality/security.md).
"""

from __future__ import annotations

import aws_cdk as cdk

app = cdk.App()

# TODO(new-ai-project): implementar los stacks en infra/stacks/.
#   KioscoData  -> DynamoDB (tabla única + GSIs), buckets S3 (lake y estáticos)
#   KioscoApi   -> Lambda (Flask + Mangum), API Gateway HTTP, CloudFront
#   KioscoBatch -> Glue job, Step Functions, EventBridge Scheduler, Athena
# Ver docs/architecture.md y specs/features/005-batch-lake/spec.md.
