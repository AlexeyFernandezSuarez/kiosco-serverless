# Validación — Spec 005

## Entorno
- Rama: `develop`
- Fecha: 2026-12-13/14
- Comandos: `pytest` (130 pruebas: 114 de la app + 16 de pipelines), `ruff check .`
- AWS: Glue 4.0, Step Functions, Scheduler, Athena; cuenta `123536463822`, `us-east-1`

## Matriz de requisitos
| FR | Prueba / evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | Scheduler `kiosco-nightly` (03:00 ART) → Step Functions → Glue | PASS | ejecución manual verificada; el cron queda armado |
| FR-2 | `test_transformations.py::test_costo_promedio_ponderado` | PASS | (10×1000 + 30×2000) / 40 = 1750 |
| FR-3 | Athena: `SELECT * FROM costs WHERE dt='2026-12-13'` → `120000`, 15 unidades | PASS | Parquet en `costs/dt=` + `avg_cost_cents` en DynamoDB |
| FR-4 | Athena: `SELECT ... FROM sales ...` → 2 unidades, 360000 de ingreso | PASS | agregado por producto |
| FR-5 | Athena: `SELECT ... FROM expiry ...` → Leche 2026-12-18 | PASS | y alerta `OPEN` en DynamoDB |
| FR-6 | Dos corridas seguidas: `alerts_created` = 0 la segunda; partición sobrescrita | PASS | idempotencia por fecha |
| FR-7 | `batch_runs`: `SUCCESS`, `{"costs":1,"sales":1,"expiry":1}` | PASS | con duración y errores |
| FR-8 | `test_job_results.py::test_registra_la_corrida` (status FAILED) | PASS | el camino de fallo deja constancia |

## Verificaciones manuales
- [x] `aws glue start-job-run` → `SUCCEEDED` en ~75 s.
- [x] Objetos Parquet en `s3://kiosco-lake-…/{costs,sales,expiry}/dt=2026-12-13/`.
- [x] Tres consultas de Athena con resultado correcto.
- [x] `avg_cost_cents` actualizado en el producto.
- [ ] Dejar que el Scheduler dispare solo a las 03:00 (requiere esperar la ventana).

## Bugs encontrados y corregidos durante la verificación
1. `SystemExit(0)` en el entrypoint → Glue lo marca como fallido.
2. `datetime.UTC` (Python 3.11+) en Glue 4.0 (Python 3.10).
3. La línea de venta no guardaba `business_date` → el agregado daba 0.
4. `batch_runs` quedaba en `RUNNING` porque el estado se fijaba después de escribir.
5. Falta `partition_keys` de `dt` → Athena no resolvía la columna.
6. Spark infería `decimal(38,18)` desde los `Decimal` de boto3 → se normaliza en el borde y se declara el esquema.
7. El zip no incluía un módulo nuevo (lista hardcodeada) → ahora empaqueta todo `pipelines/*.py`.

## Criterios de terminación
- [x] Todos los FR con PASS o evidencia manual.
- [x] Pruebas y lint en verde.
- [x] Datos de la corrida verificados en S3, DynamoDB y Athena.

## Archivos fuera de alcance
Ninguno.

## Veredicto
APPROVED

## Pendientes
- Backfill histórico de ventas anteriores a la corrección de `business_date` (las líneas
  viejas se completaron a mano en la demo; en producción iría un script idempotente).
- Notificación por correo del resultado del batch (SES), fuera del MVP.
