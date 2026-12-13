# `infra/` — infraestructura AWS (CDK en Python)

## Responsabilidad
Definir todos los recursos de AWS como código. Nada de recursos creados a mano en la consola: si no
está en CDK, no existe.

## Stacks previstos
| Stack | Recursos |
|---|---|
| `KioscoData` | DynamoDB (tabla única + 4 GSIs), buckets S3 (lake y estáticos) |
| `KioscoApi` | Lambda (Flask + Mangum), API Gateway HTTP, CloudFront, alarmas |
| `KioscoBatch` | Glue job, Step Functions, EventBridge Scheduler, Athena workgroup |

## Comandos
```bash
cd infra
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cdk synth
cdk deploy --all
```

## Reglas
- Nombres con prefijo `kiosco-`/`Kiosco-` (la política IAM de desarrollo depende de eso).
- Sin secretos: `SECRET_KEY` se genera y guarda en SSM/Secrets Manager.
- Todo recurso con costo lleva etiqueta `project=kiosco-serverless` y está en el presupuesto.
- `cdk destroy` debe dejar la cuenta limpia (excepto el bucket del lake si se decide retener datos).
