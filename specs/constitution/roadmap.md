# Roadmap — Kiosco Serverless

## Cómo se usa
Cada feature tiene estado (`draft`, `clarifying`, `approved`, `implementing`, `implemented`,
`validated`) y prioridad. Solo se empieza una feature `approved`, en orden de dependencia.

## Features
| ID | Feature | Estado | Prioridad | Depende de | Spec |
|---|---|---|---|---|---|
| 001 | Autenticación, roles y auditoría | implemented | alta | — | `specs/features/001-auth-rbac/spec.md` |
| 002 | Catálogo, proveedores y lotes | implemented | alta | 001 | `specs/features/002-catalogo-lotes/spec.md` |
| 003 | Venta FEFO con escaneo móvil | implemented | alta | 002 | `specs/features/003-venta-fefo/spec.md` |
| 004 | Alertas de vencimiento y combos | implemented | media | 002, 003 | `specs/features/004-alertas-ofertas/spec.md` |
| 005 | Batch nocturno y data lake | implemented | media | 002, 003 | `specs/features/005-batch-lake/spec.md` |
| 006 | Interfaz responsive y encuadre del código | implemented | alta | 001-004 | `specs/features/006-ui-responsive/spec.md` |

## Backlog / ideas
- Reportes en Athena expuestos por una API de solo lectura (post-MVP).
- Migración a Cognito para login federado (alternativa documentada, no planificada).
- Cola offline para ventas cuando se corta la conexión.
- Multi-kiosco (varios locales por dueño).

## Mapa de migración
| Comportamiento original | Feature |
|---|---|
| `register`, `index`, login, roles `JEFE`/`EMPLEADO` | 001 |
| `productos`, `proveedores`, `registrar_compra`, lotes | 002 |
| `scanner`, `scanner/lookup`, `venta/confirmar`, consulta FEFO | 003 |
| `alerta_vencimiento`, `ofertas`, `api/oferta_candidatos` | 004 |
| `cobol/batchcosto.cob`, `run_batch.py`, ficheros planos | 005 |
