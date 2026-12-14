# Stack tecnológico — Kiosco Serverless

## Resumen
Aplicación web serverless en AWS. Flask conserva la interfaz y las rutas existentes; DynamoDB
reemplaza a DB2 en lo transaccional; el batch del mainframe se reemplaza por PySpark en Glue que
escribe Parquet en S3, consultado con Athena.

## Lenguajes y versiones
- Python 3.12 (aplicación, pipelines, infraestructura)
- JavaScript (ES2020) para el escáner: `BarcodeDetector` nativo, ZXing donde no existe y Quagga de último respaldo
- HTML5 + CSS3 (plantillas Jinja2)
- SQL (Athena) solo para reportes

## Frameworks y librerías
| Propósito | Elección | Notas |
|---|---|---|
| Framework web | Flask 3 | Mismas rutas y plantillas que `legacy/` |
| Adaptador Lambda | Mangum | Envuelve la app WSGI |
| Plantillas | Jinja2 | Sin cambios |
| Escaneo de códigos | `BarcodeDetector` + ZXing + QuaggaJS | Nativo en Android/macOS; ZXing en WebKit y Firefox; Quagga solo si ZXing falla. Sin costo de servidor |
| Hashing | werkzeug `pbkdf2:sha256` | Igual que el original |
| CSRF | Flask-WTF | Token en todo formulario que cambia estado |
| SDK de AWS | boto3 | Solo en la capa de infraestructura |
| Batch | PySpark (AWS Glue 4.0) | Reemplaza a COBOL |
| IaC | AWS CDK v2 (Python) | Un solo lenguaje en todo el repositorio |

## Datos y persistencia
- **DynamoDB** tabla única `kiosco`: productos, lotes, ventas, usuarios, proveedores, alertas,
  ofertas, historial de precios y auditoría. Capacidad on-demand.
- **S3**: `kiosco-lake` (Parquet, particionado por `dt=`), `kiosco-static` (frontend).
- **Athena**: reportes sobre el lake; Glue Data Catalog para el esquema.
- El dinero se guarda como **entero en centavos** para evitar errores de punto flotante.

## Infraestructura y despliegue
- API Gateway HTTP API → Lambda (Flask vía Mangum) + CloudFront para los estáticos.
- EventBridge Scheduler (03:00 America/Argentina/Buenos_Aires) → Step Functions → job de Glue.
- CloudWatch: logs JSON, métricas EMF, dos alarmas. Presupuesto: 10 USD/mes.
- Stacks CDK: `KioscoData` (DynamoDB, S3), `KioscoApi` (Lambda, API, CloudFront),
  `KioscoBatch` (Glue, Step Functions, Scheduler).

## Comandos
| Tarea | Comando |
|---|---|
| Instalar | `pip install -r requirements-dev.txt` |
| Ejecutar local | `flask --app app.main run --debug` |
| Pruebas | `pytest` |
| Lint | `ruff check .` |
| Formato | `ruff format .` |
| Sintetizar infra | `cd infra && cdk synth` |
| Desplegar | `cd infra && cdk deploy --all` |
| Batch local | `python pipelines/run_local.py --date 2026-12-14` |

## Dependencias permitidas y prohibidas
- Permitidas: Flask, Mangum, boto3, Flask-WTF, werkzeug, pydantic (validación), pytest, ruff,
  aws-cdk-lib, constructs, pyspark (solo en el runtime de Glue).
- Prohibidas: ORMs sobre DynamoDB (emular SQL), `db2`, `ibm_db`, `pyodbc`, Docker en producción y
  cualquier dependencia que necesite un servidor propio.
- Agregar una dependencia requiere una entrada de ADR y aprobación.

## Arquitectura y patrones
- Monolito modular por capas: `interfaces/` (rutas, plantillas) → `application/` (casos de uso) →
  `domain/` (reglas puras: FEFO, costos, ofertas) → `infrastructure/` (DynamoDB, S3, clientes AWS).
- La capa de dominio no importa AWS; es pura y se prueba por completo con tests unitarios.
- Patrón repositorio: la aplicación no conoce las claves de DynamoDB.
- Los eventos económicos (venta, compra) son append-only; el stock es una proyección.

## Convenciones
- Código e identificadores en inglés; documentación y comentarios en español (es-MX).
- Conventional Commits (mensaje en español); git flow con `main`, `develop`, `feature/*`,
  `release/*`, `hotfix/*`.
- Sin secretos en el repositorio; configuración por variables de entorno.

## SDD
- Nivel: spec-anchored + spec-as-source.
- La spec manda; el código se deriva. Los cambios de comportamiento empiezan en `spec.md`.
