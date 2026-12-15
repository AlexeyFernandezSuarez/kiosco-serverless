# AGENTS.md — Kiosco Serverless

Sistema de inventario y punto de venta para kioscos de barrio, migrado de un despliegue en IBM
LinuxONE (Flask + DB2 + COBOL) a una arquitectura serverless con data lake en AWS. Está pensado
para dueños y empleados de kioscos que necesitan control de stock, ventas FEFO e inteligencia de
negocio nocturna sin administrar servidores.

## Estado
- Fase: Release 1.0.0 publicada en `main` (tag `v1.0.0`), 6 de 6 features desplegadas en AWS
- Pruebas: 171 automatizadas offline (149 de app + 22 de pipelines), 5 E2E con boto3 contra AWS real
  y `scripts/e2e.py` con 14 comprobaciones contra la demo
- Última actualización: 2026-12-15

## Stack y estructura
- Stack: Python 3.12, Flask 3, Mangum, Jinja2, `BarcodeDetector` nativo, ZXing (navegadores sin detector)
  y Quagga de último respaldo; AWS CDK (Python) para infraestructura
- Datos: DynamoDB (tabla única + GSIs) para OLTP; S3 + Parquet + Glue + Athena para analítica
- Batch: PySpark en AWS Glue, orquestado por EventBridge Scheduler + Step Functions
- Arquitectura: monolito modular por capas (interfaz → aplicación → dominio → infraestructura)
- Carpetas clave: `app/` (Flask), `infra/` (CDK), `pipelines/` (PySpark), `legacy/` (app original,
  solo lectura), `specs/`, `docs/`, `tests/`

## Comandos
- Instalar: `python -m venv .venv && pip install -r requirements-dev.txt`
- Desarrollo local: `flask --app app.main run --debug`
- Tests: `pytest`
- Lint/formato: `ruff check . && ruff format --check .`
- Build/despliegue: `cd infra && cdk deploy`
- End-to-end: `python scripts/e2e.py --url <url> --user flor --password <clave>`

## Mapa de documentación
| Ruta | Cuándo leerla |
|---|---|
| `specs/README.md` | Cómo funciona el SDD aquí y en qué orden se lee |
| `specs/constitution/mission.md` | Propósito del producto y no-objetivos |
| `specs/constitution/roadmap.md` | Lista de features y su estado |
| `specs/constitution/tech-stack.md` | Stack, versiones y dependencias permitidas |
| `specs/constitution/principles.md` | Principios no negociables |
| `specs/features/001-auth-rbac/spec.md` | Feature activa (la primera) |
| `specs/templates/` | Plantillas para nuevas especificaciones |
| `docs/architecture.md` | Módulos, límites y flujo de datos |
| `docs/data-model.md` | Claves de DynamoDB y patrones de acceso |
| `docs/batch-pipeline.md` | Pipeline nocturno de PySpark y layout del lake |
| `docs/quality/testing.md` | Pirámide de pruebas y comandos |
| `docs/quality/security.md` | Autenticación, secretos y auditoría |
| `docs/quality/responsive.md` | Tamaños, navegadores y objetivos táctiles verificados |
| `docs/ui-design.md` | Interfaz de Florencia: reglas, archivos y Productos = Depósito |
| `docs/harness/README.md` | Skills, MCPs y comandos disponibles |
| `docs/report/Informe-Migracion.pdf` | Informe técnico de la migración (para el equipo) |
| `docs/discovery/answers.md` | Decisiones tomadas con el usuario |
| `docs/adr/` | Registros de decisiones de arquitectura |
| `docs/diagrams/` | Diagramas drawio (contexto, contenedores, ER, DynamoDB, FEFO, batch, UML, AWS) |
| `MEMORY.md` | Memoria de trabajo: estado, decisiones, próximos pasos |

## Flujo de trabajo (SDD)
- Leer `specs/README.md` y la spec activa antes de tocar código.
- Ningún cambio de comportamiento sin spec → clarify → plan → tasks → implement → validate.
- Una tarea a la vez; pruebas primero; parar al terminar.
- Actualizar `MEMORY.md` al final de cada tarea o sesión.
- Git flow: `main` es producción, `develop` integra; se trabaja en `feature/*`.
- **Nunca hacer merge, `git flow feature finish` ni tocar `develop`/`main` sin pedido explícito
  del usuario.** El trabajo se deja commiteado en la rama de la feature y se espera instrucción.

## Idioma (requisito permanente)
- **Toda la documentación se escribe en español** (español neutro de México), incluidos `AGENTS.md`,
  `MEMORY.md`, `README.md`, `specs/` y `docs/`. Este es un requisito del evento Código Facilito
  (México) y prevalece sobre cualquier convención por defecto de herramientas o plantillas.
- **Todo el código va comentado profesionalmente en español**: docstring de módulo con propósito y
  responsabilidad; docstring de función pública con parámetros, retorno y errores; comentarios solo
  donde la decisión no es obvia (reglas de negocio, límites de AWS, compensaciones de rendimiento).
- **Identificadores, nombres de archivos, rutas, comandos y claves JSON siguen en inglés** (código y
  API son universales); lo que se traduce es la prosa: documentación y comentarios.
- La interfaz de usuario se mantiene en español (es-AR), igual que en la aplicación original.
- Prohibido comentar lo obvio (`# suma uno`) o dejar comentarios desactualizados: un comentario que
  miente es peor que no tenerlo.

## Diseño de interfaz (regla permanente)
- La interfaz (plantillas, CSS y JavaScript de interacción) es de **Florencia**. Ningún cambio de
  backend, agente o mantenimiento puede sobrescribir, revertir ni reemplazar su diseño.
- Toda pantalla nueva o variación se subordina al sistema de diseño ya implementado; si algo no
  encaja, **se adapta el backend**, no la UI. Ante la duda, se consulta antes de tocar plantillas o
  estilos. La **única excepción** es ajustar la integración con el backend, siempre coordinado con ella.
- **Productos = Depósito**: `/productos` es la única pantalla y `/deposito` solo redirige. El alta de
  producto vive en el modal de Precios, con escaneo por cámara.
- Mapa de archivos y reglas de trabajo: `docs/ui-design.md`.

## Convenciones
- Nombres: `snake_case` en Python, `PascalCase` en constructos CDK, `kebab-case` en specs.
- Commits: Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`), mensaje en español.
- Autoría: Alexey `123957257+AlexeyFernandezSuarez@users.noreply.github.com`; Florencia
  `101722962+florenciasombra@users.noreply.github.com`. Un correo `@users.noreply.github.com` sin
  ID y usuario pertenece a otra cuenta y GitHub atribuye los commits a un desconocido.
- Sin secretos en el repositorio; usar `.env` y `.env.example`.

## Límites
- Siempre: mantener `legacy/` intacto (es la referencia de comportamiento).
- Preguntar antes de: nuevas dependencias, cambios de esquema, movimientos estructurales y recursos
  de AWS que generen costo.
- Nunca: reescribir `legacy/`, subir secretos, usar `rm -rf`, poner credenciales de AWS en el código.

## Verificación
- Tests: `pytest` (unitarios + contrato); las pruebas de paridad comparan con `legacy/`
- Lint: `ruff check .`
- Build: `cd infra && cdk synth`
- Terminado cuando: pruebas en verde + criterios de aceptación cumplidos + sin archivos fuera de alcance

## Memoria
- Al empezar: leer `MEMORY.md`.
- Al terminar: actualizarlo (estado, decisiones, próximos pasos, errores).
- Máximo ~60 líneas; el detalle va a `docs/memory/sessions/`.

## Arnés instalado
- Skills: ninguna instalada a nivel de proyecto (las del stack están en el entorno global del usuario)
- MCPs: drawio (global, usado para generar `docs/diagrams/`); Chrome DevTools para revisar la UI
- Comandos: ninguno instalado a nivel de proyecto
- Subagentes: ninguno instalado a nivel de proyecto
