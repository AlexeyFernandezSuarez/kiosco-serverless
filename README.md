# Kiosco Serverless

Sistema de inventario y punto de venta para kioscos de barrio, migrado de un despliegue en IBM
LinuxONE (Flask + DB2 + COBOL) a AWS serverless con data lake en Parquet. Pensado para dueños y
empleados de kioscos: escaneo con la cámara del celular, rotación FEFO, alertas de vencimiento con
combos sugeridos e inteligencia de negocio nocturna.

## Demo

- URL: **https://d1auin308obwv.cloudfront.net**
- Usuario demo: `flor` · contraseña: `kiosco-flor-2026` (rol dueño). También existe `alex` para pruebas
  del equipo. Son cuentas de demostración con datos ficticios: se rotan y se retiran al terminar el evento.
- Estado: **las 6 features implementadas y desplegadas** — autenticación y roles, catálogo y lotes,
  venta FEFO con escáner (detector nativo del navegador + Quagga de respaldo), alertas y combos,
  batch nocturno con data lake, e interfaz responsive con tablero del dueño.

## Inicio rápido
1. Requisitos: Python 3.12, Node 22 (solo para diagramas), AWS CLI v2, AWS CDK v2
2. Instalar: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
3. Desarrollo: `flask --app app.main run --debug`
4. Pruebas: `pytest`
5. Desplegar: `cd infra && cdk deploy`

## Estructura
```
app/            Aplicación Flask (rutas, servicios, repositorios, plantillas)
infra/          AWS CDK (Python): API Gateway, Lambda, DynamoDB, S3, Glue, Athena
pipelines/      Jobs PySpark del batch nocturno (Glue)
legacy/         App original Flask + COBOL + DB2 — referencia de solo lectura
specs/          SDD: constitución, features, plantillas
docs/           Arquitectura, modelo de datos, pipeline, ADR, calidad, diagramas
tests/          Pruebas unitarias, de repositorio y de paridad
```

## Qué cambia respecto de la versión mainframe
| Original (IBM LinuxONE) | Este repositorio (AWS) |
|---|---|
| Flask en una VM LinuxONE | Flask + Mangum en Lambda detrás de API Gateway HTTP API |
| DB2 en Docker | DynamoDB tabla única con GSIs |
| Batch COBOL sobre ficheros planos (`costos.dat`, `vencimientos.dat`) | PySpark en Glue sobre un data lake Parquet en S3 |
| Resultados reinyectados releyendo ficheros | Glue escribe en DynamoDB y en Parquet; Athena consulta el lake |
| Cron manual en el host | EventBridge Scheduler + Step Functions |
| Sesiones en Flask y usuarios en DB2 | Mismo modelo, usuarios en DynamoDB y auditoría en su propia tabla |

`legacy/` conserva el código original sin tocar, de modo que cada regla de negocio pueda compararse
contra la implementación de referencia.

## Documentación

- Regenerar el informe técnico: `node scripts/build_report.js` (portada sin número, índice clickeable en romanos y cuerpo desde 1).
- Producto: `specs/constitution/mission.md`
- Roadmap: `specs/constitution/roadmap.md`
- Stack: `specs/constitution/tech-stack.md`
- Arquitectura: `docs/architecture.md`
- Modelo de datos: `docs/data-model.md`
- Pipeline del batch: `docs/batch-pipeline.md`
- SDD: `specs/README.md`
- Memoria: `MEMORY.md`
- Calidad: `docs/quality/testing.md`, `docs/quality/security.md`
- Arnés: `docs/harness/README.md`
- Informe de migración: `docs/report/Informe-Migracion.pdf`
- Diagramas: `docs/diagrams/` (`.drawio` editable + `.png` exportado)

## Flujo de desarrollo
Spec-Driven Development: la especificación manda y el código se deriva de ella. Un cambio de
comportamiento empieza en `spec.md`, sigue en `clarification.md`, `plan.md` y `tasks.md`, y solo
después toca el código. Git flow: `main` (producción) ← `release/*` ← `develop` ← `feature/*`.

## Idiomas
La documentación y los comentarios del código están en **español** (requisito del evento Código
Facilito, México). Los identificadores, rutas y comandos se mantienen en inglés. La interfaz de
usuario está en español (es-AR), igual que en la aplicación original.

## Equipo

- **Florencia Sombra** — autora del sistema original del kiosco: inventario, ventas y
  control de vencimientos. Coautora de la migración a AWS: orientación de negocio,
  revisión funcional, validación con el kiosco y aprobación de las decisiones técnicas.
- **Alexey Fernández Suárez** — coautor de la migración a AWS: arquitectura serverless,
  datos, pipelines, infraestructura y documentación.

El alcance, las reglas de negocio y las decisiones de arquitectura se definieron en conjunto.

## Contribuir
Abrir una rama `feature/*` desde `develop`, usar Conventional Commits y actualizar la spec activa y
`MEMORY.md` en el mismo pull request.

## Licencia
MIT — ver `LICENSE`. La aplicación original en `legacy/` se atribuye a su autora.
