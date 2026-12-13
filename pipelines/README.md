# `pipelines/` — batch PySpark

## Responsabilidad
Reemplaza el módulo COBOL. Calcula costo promedio ponderado, agrega ventas del día y detecta
vencimientos, y escribe Parquet en el data lake.

## Archivos previstos
- `transformations.py`: funciones puras de Spark (reciben y devuelven DataFrames).
- `glue_job.py`: punto de entrada del job de Glue (lee parámetros, orquesta, escribe).
- `run_local.py`: ejecuta la misma transformación con datos de `legacy/data/` y salida local.

## Reglas
- La transformación no sabe dónde lee ni dónde escribe: recibe rutas por parámetro.
- Idempotente por `business_date`: repetir una fecha produce el mismo resultado.
- Sin lógica de negocio duplicada: las reglas de dinero viven en `app/domain/` y acá solo se aplican
  a DataFrames.
