# Registros de decisiones de arquitectura (ADR)

Un ADR por decisión importante. No duplica la constitución: explica el **porqué** y las alternativas
descartadas.

| ADR | Tema | Estado |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Registrar las decisiones de arquitectura | aceptado |
| [0002](0002-dynamodb-vs-aurora.md) | DynamoDB en vez de Aurora Serverless o DB2 | aceptado |
| [0003](0003-auth.md) | Autenticación propia en vez de Cognito | aceptado |
| [0004](0004-batch-glue-parquet-athena.md) | Glue + Parquet + Athena en vez de EMR o Redshift | aceptado |

## Cómo se escribe uno nuevo
1. Copiar la estructura de un ADR existente.
2. Numerarlo correlativo.
3. Estado: `propuesto`, `aceptado`, `reemplazado por NNNN`.
4. Nunca se edita un ADR aceptado para cambiar la decisión: se crea otro que lo reemplaza.
