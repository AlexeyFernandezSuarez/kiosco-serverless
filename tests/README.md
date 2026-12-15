# `tests/` — pruebas

## Organización
```
tests/
  domain/         reglas puras (FEFO, costos, dinero, roles)
  application/    casos de uso con repositorios falsos
  interfaces/     contrato HTTP (401/403/409/422, CSRF) y baja de proveedores
  infrastructure/ repositorios contra DynamoDB local (moto)
  pipelines/      transformaciones Spark, entorno Glue y orquestación del batch con moto
  e2e/            pruebas end-to-end con boto3 contra AWS real (marcadas e2e_aws)
  parity/         comparación contra legacy/
  fixtures/       datos de ejemplo en JSON
```

## Comandos
```bash
pytest                              # todo lo offline (171 pruebas; 5 e2e_aws omitidas)
pytest tests/domain -q              # solo reglas puras, sin AWS
pytest tests/pipelines -q           # batch: Spark, Glue y orquestación
KIOSCO_AWS_E2E=1 pytest tests/e2e -q  # E2E real con boto3 (fuerza Glue, S3, Athena)
pytest -k fefo                      # por nombre
```

## Reglas
- Una prueba por comportamiento, con nombre en forma de frase.
- Sin reloj real: `now` entra como parámetro.
- Sin `sleep`; la concurrencia se prueba con transacciones condicionales simuladas.
- Cada `FR-n` de las specs tiene al menos una prueba que lo nombra.
