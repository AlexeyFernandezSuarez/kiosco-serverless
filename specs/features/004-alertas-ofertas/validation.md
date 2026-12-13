# Validación — Spec 004

## Entorno
- Rama: `develop`
- Fecha: 2026-12-14
- Comandos: `pytest` (111 pruebas en total), `ruff check .`, `ruff format --check .`

## Matriz de requisitos
| FR | Prueba / evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | `test_alerts.py::test_ventana_inclusiva` + `test_alerts_use_cases.py::test_refresh_crea_alertas_para_lotes_por_vencer` | PASS | ventana de 7 días, inclusiva |
| FR-2 | `test_alerts_use_cases.py::test_refresh_es_idempotente` | PASS | clave `ALERT#<lot_id>`; repetir no duplica |
| FR-3 | `test_alerts.py::test_combo_cubre_costo_y_margen` + `test_alerts_routes.py::test_el_duenio_obtiene_un_combo_posible` | PASS | el combo cubre costo con margen ≥ 10 % |
| FR-4 | `test_alerts.py::test_sin_margen_posible_no_se_propone_combo` | PASS | devuelve `possible: false` con mensaje |
| FR-5 | `test_alerts_use_cases.py::test_guardar_oferta_persiste_los_items` | PASS | nombre, precio, ítems y margen persistidos |
| FR-6 | `test_alerts_use_cases.py::test_resolver_saca_la_alerta_de_la_cola` | PASS | estado `RESOLVED` + auditoría |
| FR-7 | `test_alerts_use_cases.py::test_resolver_saca_la_alerta_de_la_cola` | PASS | sale de la cola abierta (índice por estado) |
| FR-8 | `test_alerts_use_cases.py::...` (count_open) | PASS | el conteo se expone en la vista |

## Verificaciones manuales
- [x] La página lista los productos por vencer con días restantes.
- [x] «Sugerir combo» devuelve precio, costo y margen calculados en el servidor.
- [x] «Guardar oferta» persiste la oferta y lo confirma.
- [x] «Resolver» saca la alerta de la cola.
- [ ] Verificar en un día distinto que la ventana se mueve (depende de la fecha comercial).

## Criterios de terminación
- [x] FR en PASS o PARTIAL justificado.
- [x] Pruebas y lint en verde.
- [x] El precio del combo se recalcula al guardar (no se confía en el navegador).

## Archivos fuera de alcance
Ninguno.

## Veredicto
APPROVED

## Pendientes
- Enviar la alerta por correo (SES) queda para la feature 005, cuando exista el pipeline nocturno.
- El combo propone hasta tres productos; el dueño puede ajustar el precio en una segunda fase.
