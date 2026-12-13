# ADR 0004 — Glue + Parquet + Athena en vez de EMR o Redshift

## Estado
Aceptado

## Contexto
El batch original procesa ficheros planos con COBOL y produce históricos. El requisito es PySpark
sobre servicios de big data de AWS, con costo bajo y sin clúster que administrar. El volumen esperado
es de decenas de miles de lotes y hasta un millón de líneas de venta por corrida.

## Decisión
Job de PySpark en **AWS Glue**, salida **Parquet** particionada por `dt=` en S3 y consulta con
**Athena** sobre el Glue Data Catalog.

## Alternativas consideradas
| Alternativa | Por qué no |
|---|---|
| EMR serverless | Más potente, pero más superficie de configuración y arranque más lento para este volumen |
| Redshift Serverless | Excelente para BI interactivo, pero costo mínimo por hora y copia de datos adicional |
| Lambda con pandas | Límite de 15 min y 10 GB; no es "big data" y no escala a millones de filas |
| Kinesis/Firehose | El caso es batch nocturno, no streaming |

## Consecuencias
- Latencia de arranque de Glue (1–3 min): el batch nunca se presenta como síncrono.
- Parquet + particiones mantiene el costo de Athena en centavos.
- El job local (`pipelines/run_local.py`) permite probar la transformación sin AWS.
