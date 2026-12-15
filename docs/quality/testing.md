# Pruebas — Kiosco Serverless

## Pirámide
| Nivel | Qué prueba | Herramienta | Cantidad esperada |
|---|---|---|---|
| Unitario | Reglas puras: FEFO, costo promedio, márgenes, roles, dinero | `pytest` | Muchas, rápidas |
| Aplicación | Casos de uso con repositorios falsos | `pytest` | Media |
| Contrato HTTP | Rutas, códigos 401/403/409/422, CSRF | cliente de pruebas de Flask | Media |
| Integración | Repositorios reales contra DynamoDB local (`moto`) | `pytest` + `moto` | Pocas |
| Paridad | Comportamiento contra `legacy/` | `pytest` + fixtures extraídos | Las justas |
| End-to-end HTTP | Flujo completo desplegado por HTTP (login → producto → compra → escaneo → venta → alerta → combo → logout) | `scripts/e2e.py` | 14 comprobaciones |
| End-to-end AWS | Scheduler 03:00 ART, Step Functions, Glue, DynamoDB, S3 Parquet, Athena y consistencia contra la fuente | `pytest` + `boto3` (marcadas `e2e_aws`) | 5 pruebas |

## Comandos
```bash
pytest                       # 171 pruebas offline: 149 de app (unidad, aplicación, contrato, integración, proveedores) y 22 de pipelines
pytest tests/domain          # solo reglas puras, sin AWS
pytest tests/pipelines       # transformaciones Spark, argumentos de Glue, orquestación con moto (requiere pyspark y Java para Spark)
ruff check . && ruff format --check .
node --check app/static/javascript/*.js   # sintaxis del JavaScript
python scripts/cleanup_demo.py            # borra los datos que deja el E2E

# End-to-end contra el entorno real (no corre en CI: necesita credenciales y datos)
python scripts/e2e.py --url https://d1auin308obwv.cloudfront.net --user alex --password ...

# End-to-end del batch contra AWS real (crea datos efímeros, fuerza Glue y los limpia)
KIOSCO_AWS_E2E=1 pytest tests/e2e -q
```

Las pruebas `e2e_aws` están marcadas y se omiten por defecto (`5 skipped`) para que un `pytest`
común siga siendo offline. Con `KIOSCO_AWS_E2E=1` se ejecutan de verdad contra la cuenta desplegada;
verifican la configuración del Scheduler, Step Functions, Glue, catálogo/Athena, fuerzan una corrida
nocturna real y comparan S3/Athena con DynamoDB sin duplicar filas.

### End-to-end

`scripts/e2e.py` usa solo la biblioteca estándar (cookies y CSRF incluidos) y crea sus propios
datos con códigos únicos, así que se puede repetir. Verifica, en orden: login, catálogo, alta de
producto, proveedor, compra de un lote que vence en 3 días, escaneo con FEFO, venta, descuento de
stock, aparición de la alerta, sugerencia de combo con margen, guardado de la oferta, resolución
y logout. Termina con código 0 solo si pasan las 14 comprobaciones.

## Convenciones
- Un archivo de prueba por módulo: `tests/domain/test_fefo.py`.
- Nombre de la prueba = comportamiento: `test_consume_earliest_expiry_even_if_inserted_last`.
- Sin `sleep`, sin reloj real: `now` entra como parámetro.
- Fixtures en `tests/fixtures/` como JSON legible, generadas a partir de `legacy/` cuando aplique.

## Cobertura
- Mínimo: 85 % en `app/domain/`, 70 % global.
- La cobertura no mide si la regla es correcta: por eso cada `FR-n` tiene una prueba con nombre
  explícito y `validation.md` la referencia.

## Pruebas de paridad
Toman una entrada de `legacy/` (por ejemplo `legacy/cobol/costos.dat`) y comparan el resultado del
nuevo dominio con el que produjo COBOL en `legacy/cobol/historico.dat`. Si difieren, gana `legacy/`
hasta que una spec diga lo contrario.

## Datos de prueba
- Un kiosco con 10 productos y 30 lotes cubre FEFO, vencimientos y márgenes.
- Casos límite obligatorios: lote vencido, lote en cero, venta concurrente, precio 0, cantidad 0.

## Definición de terminado
- Pruebas en verde y `ruff` limpio.
- Cada FR de la spec con al menos una prueba o una verificación manual en `validation.md`.
- Sin archivos fuera de alcance.
- `MEMORY.md` actualizado.

## Reproducir un error antes de arreglarlo
1. Escribir una prueba que falle con el caso reportado.
2. Confirmar que falla por la razón correcta (no por un import roto).
3. Arreglar.
4. Dejar la prueba como regresión.


## Compatibilidad de interfaz

La matriz de dispositivos, navegadores y objetivos táctiles verificados está en
`docs/quality/responsive.md`.
