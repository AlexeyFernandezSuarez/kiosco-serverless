# Pipeline del batch y data lake

## Qué reemplaza
En el original, Python extraía de DB2 a `costos.dat` y `vencimientos.dat`, COBOL los procesaba y
escribía `historico.dat` y `alertas.dat`, y Python reinyectaba los resultados. Ese intercambio de
ficheros planos se reemplaza por un lake en S3 con Parquet, un job de PySpark en Glue y Athena como
motor de consulta.

## Flujo
```mermaid
flowchart LR
  S[EventBridge Scheduler<br/>03:00 ART] --> SF[Step Functions]
  SF --> G1[Glue: extract + transform]
  G1 -->|Parquet| L[(S3 lake)]
  G1 -->|avg_cost, alertas| D[(DynamoDB)]
  G1 -->|batch_runs| D
  A[Athena] --> L
  Q[Dueño] --> A
```

## Etapas del job
1. **Extract**: lee lotes activos, ventas del día y productos. Fuente: export de DynamoDB a S3
   (`dynamodb-export`) o lectura directa con el conector; el export es más barato para volumen.
2. **Transform**:
   - `costs`: por producto, `sum(quantity * unit_cost_cents) / sum(quantity)` sobre `quantity > 0`.
   - `sales`: agregado diario por producto (unidades, ingresos, costo) desde las líneas de venta.
   - `expiry`: lotes con `expiry_date` dentro de `EXPIRY_WINDOW_DAYS` (por defecto 7).
3. **Load**:
   - Escribe Parquet en `s3://$LAKE_BUCKET/{costs,sales,expiry}/dt=YYYY-MM-DD/`.
   - Actualiza `avg_cost_cents` en los productos de DynamoDB.
   - Hace upsert de `EXPIRY_ALERT` (una por lote, sin duplicar).
   - Registra la corrida en `BATCH#<fecha> / RUN#<timestamp>`.

## Layout del lake
```
s3://kiosco-lake/
  costs/dt=2026-12-14/part-00000.parquet
  sales/dt=2026-12-14/part-00000.parquet
  expiry/dt=2026-12-14/part-00000.parquet
  _checkpoints/            (marcas de idempotencia por fecha)
```

Reglas: Snappy, `dt=` como última partición, sin carpetas vacías sin esquema.

## Idempotencia
- La corrida es por `business_date` (zona America/Argentina/Buenos_Aires).
- Antes de escribir, el job borra `s3://…/costs/dt=<fecha>/` (o escribe con `mode=overwrite`
  particionado) y reemplaza los agregados de esa fecha.
- Las alertas se escriben con clave determinista `ALERT#<lot_id>`: repetir no duplica.
- `batch_runs` registra cada intento; el estado final es el último.

## Notas de implementación (verificadas en AWS)

- **Ruta con partición**: el job escribe en `costs/dt=YYYY-MM-DD/` con `mode=overwrite`.
  La partición va en la ruta, no con `partitionBy`, porque cada corrida reescribe solo
  su carpeta y repetir una fecha deja exactamente las mismas filas.
- **Tipos**: DynamoDB guarda números como `N`; el `Decimal` aparece recién al
  deserializar con boto3. El job normaliza en el borde (`pipelines/normalize.py`) y
  declara el esquema de Spark, para que el Parquet sea `bigint` y coincida con Athena.
- **Athena sin crawler**: las tres tablas usan *partition projection* sobre `dt`, con
  `dt` declarado como partition key. Sin esa clave, la columna no existe para Athena.
- **Runtime**: Glue 4.0 corre Python 3.10; el código no debe usar APIs de 3.11+
  (`datetime.UTC`) ni depender de paquetes fuera del zip.
- **Empaquetado**: `scripts/build_pipelines.py` zipea todo `pipelines/*.py` como
  `--extra-py-files`; el `--script` es `pipelines/entry.py`.
- **Sin `SystemExit` en el entrypoint**: Glue lo interpreta como corrida fallida aunque
  el trabajo haya terminado.

## Fallos
| Fallo | Comportamiento |
|---|---|
| Glue no arranca | Step Functions reintenta 2 veces con backoff |
| Error en transform | se aborta sin escribir; la partición anterior queda intacta |
| Error al escribir en DynamoDB | se reintenta por ítem; si persiste, la corrida queda `PARTIAL` |
| Datos vacíos | corrida `SUCCESS` con particiones vacías y esquema |

## Consultas de Athena (documentadas)
```sql
-- Costo promedio por producto de la última corrida
SELECT product_id, avg_cost_cents
FROM costs
WHERE dt = (SELECT max(dt) FROM costs)
ORDER BY avg_cost_cents DESC
LIMIT 20;

-- Ventas de la semana
SELECT product_id, sum(units) AS units, sum(revenue_cents) AS revenue
FROM sales
WHERE dt BETWEEN '2026-12-08' AND '2026-12-14'
GROUP BY product_id
ORDER BY revenue DESC;
```

## Costo estimado
| Servicio | Supuesto | Costo mensual |
|---|---|---|
| Glue | 1 corrida/día, 2 DPU, 5 min | ~2,20 USD |
| S3 | 1 GB Parquet + requests | ~0,05 USD |
| Athena | 1 GB escaneado/mes | ~0,005 USD |
| Step Functions | 30 corridas | despreciable |

## Ejecución local
```bash
python pipelines/run_local.py --date 2026-12-14 --source legacy/data
```
Lee los ficheros de ejemplo de `legacy/data/` y escribe Parquet en `data/local/`, para probar la
lógica sin AWS. El job en Glue usa el mismo módulo de transformación.

## Contrato con la aplicación
- El batch **no** atiende peticiones: escribe resultados que la app lee después.
- La app nunca calcula promedios en caliente: lee `avg_cost_cents` del producto.
- Los reportes se consultan en Athena; si se necesitan en la UI, se expone una API de solo lectura
  (backlog).
