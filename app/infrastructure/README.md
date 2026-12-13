# Capa de infraestructura

Adaptadores concretos de AWS. Es la única capa que importa `boto3`.

Previsto:
- `repositories/users.py`: usuarios en DynamoDB.
- `repositories/products.py`, `lots.py`, `sales.py`, `alerts.py`, `offers.py`, `audit.py`.
- `dynamodb.py`: cliente único, nombres de tabla e índices, helpers de transacción.
- `lake.py`: escritura/lectura de Parquet en S3 (solo para reportes delgados).

Reglas:
- Las claves (`PRODUCT#<id>`, `LOT#<vencimiento>#<id>`) se construyen **solo acá**.
- Toda escritura que cambie stock va en transacción (`TransactWriteItems`).
- Los errores de AWS se traducen a errores de dominio antes de salir de esta capa.
