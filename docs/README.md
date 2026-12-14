# Documentación — índice

Todo en español (requisito del evento). Los identificadores y rutas se mantienen en inglés.

## Orden de lectura recomendado
1. [`README.md`](../README.md) — qué es y cómo se ejecuta.
2. [`AGENTS.md`](../AGENTS.md) — reglas para trabajar en el repositorio.
3. [`specs/README.md`](../specs/README.md) — cómo se usa el SDD.
4. [`specs/constitution/mission.md`](../specs/constitution/mission.md) — propósito y no-objetivos.
5. [`docs/architecture.md`](architecture.md) — módulos, límites y flujo de datos.
6. [`docs/data-model.md`](data-model.md) — claves y patrones de DynamoDB.
7. [`docs/batch-pipeline.md`](batch-pipeline.md) — pipeline nocturno y lake.
8. [`docs/quality/testing.md`](quality/testing.md), [`docs/quality/security.md`](quality/security.md) y
   [`docs/quality/responsive.md`](quality/responsive.md).
9. [`docs/adr/`](adr/) — decisiones y alternativas descartadas.
10. [`docs/diagrams/`](diagrams/) — diagramas drawio y sus PNG.

## Índice
| Documento | Qué contiene |
|---|---|
| `docs/architecture.md` | Contexto, contenedores, módulos, flujo de datos, observabilidad |
| `docs/data-model.md` | Tabla única, GSIs, patrones de acceso, forma de los ítems |
| `docs/batch-pipeline.md` | Etapas del job, layout del lake, idempotencia, consultas Athena, costos |
| `docs/quality/testing.md` | Pirámide de pruebas, comandos, paridad con `legacy/` |
| `docs/quality/security.md` | Amenazas, autenticación, acceso a AWS, datos personales |
| `docs/quality/responsive.md` | Tamaños, navegadores, objetivos táctiles y motores del escáner |
| `docs/ENTREGA.md` | Campos y checklist para el formulario del hackathon |
| `docs/discovery/answers.md` | Decisiones tomadas con el usuario y supuestos |
| `docs/discovery/open-questions.md` | Preguntas abiertas y su impacto |
| `docs/adr/` | Registros de decisiones (stack, datos, auth, batch) |
| `docs/memory/README.md` | Protocolo de memoria entre sesiones |
| `docs/harness/README.md` | Skills, MCPs, comandos y subagentes |
| `docs/diagrams/` | Diagramas `.drawio` y `.png`: contexto, contenedores, casos de uso, clases, ER, DynamoDB, FEFO, batch, AWS |
| `docs/report/Informe-Migracion.pdf` | Informe técnico de la migración (stack, diagramas, pruebas, operación). Se regenera con `node scripts/build_report.js` (portada sin número, índice romano clickeable y cuerpo desde 1) |
| `specs/` | Constitución, features y plantillas |

## Convención de diagramas
Cada diagrama vive como `.drawio` (editable) y `.png` (para el README y la presentación). Los nombres
describen el contenido, no el orden: `01-context`, `02-containers`, `03-use-cases`,
`04-class-model`, `05-er-model`, `06-dynamodb-table`, `07-fefo-sequence`, `08-batch-pipeline`,
`09-aws-services`.
