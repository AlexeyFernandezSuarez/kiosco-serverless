# Validación — Spec 002

## Entorno
- Rama: `develop` (commit con la feature 002)
- Fecha: 2026-12-14
- Comandos: `pytest` (69 pruebas en total), `ruff check .`, `ruff format --check .`

## Matriz de requisitos
| FR | Prueba / evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | `test_catalog.py::test_codigo_de_barras_duplicado_es_conflicto` + `test_catalog_routes.py::test_codigo_duplicado_responde_409` | PASS | 409 en el caso de uso y en HTTP |
| FR-2 | `test_money.py` (9 pruebas) + `test_catalog_domain.py::test_precio_derivado_del_costo_y_margen` | PASS | centavos enteros, redondeo half-up, precio derivado del margen |
| FR-3 | `test_catalog.py::test_cambio_de_precio_guarda_historial` | PASS | historial con precio anterior y nuevo + auditoría |
| FR-4 | `test_catalog.py::test_proveedor_y_recepcion_de_compra` | PASS | el lote queda con costo, vencimiento y proveedor |
| FR-5 | `test_catalog_domain.py::test_lote_con_vencimiento_anterior_a_la_recepcion_falla` | PASS | 422 desde el dominio; la ruta lo propaga |
| FR-6 | `test_catalog.py::test_listado_con_stock_total` | PASS | suma de lotes con cantidad > 0 |
| FR-7 | `test_lote_sin_cantidad_falla` + `list_products_with_stock` | PARTIAL | el lote se guarda igual y el listado lo ignora; falta la transición explícita a `EXHAUSTED` cuando FEFO descuente (feature 003) |
| FR-8 | `test_catalog_domain.py::test_proveedor_sin_identificacion_fiscal_falla` | PASS | validación en el dominio |

## Verificaciones manuales
- [x] Crear producto desde el navegador (CloudFront) y verlo en la tabla con stock 0.
- [x] Crear proveedor.
- [x] Registrar compra y ver el stock actualizado.
- [x] Cambiar un precio y comprobar la fila en `HIST#`.
- [ ] Confirmar el 409 en el navegador (el formulario vuelve con mensaje y estado 409).

## Criterios de terminación
- [x] Todos los FR en PASS o PARTIAL con justificación.
- [x] Sin archivos fuera de alcance.
- [x] Pruebas y lint en verde.

## Archivos fuera de alcance
Ninguno.

## Veredicto
APPROVED (FR-7 parcial, se completa con la feature 003).

## Pendientes
- `scan` de productos y proveedores: aceptable para un kiosco, pero si el catálogo crece hay que
  pasar a un índice por categoría.
- El stock negativo no está bloqueado: se resuelve en FEFO con la condición `quantity > 0`.
