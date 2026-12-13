# Validación — Spec 003

## Entorno
- Rama: `develop`
- Fecha: 2026-12-14
- Comandos: `pytest` (87 pruebas en total), `ruff check .`, `ruff format --check .`

## Matriz de requisitos
| FR | Prueba / evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | `test_sales.py::test_lookup_devuelve_stock_y_lote_fefo` + `test_sales_routes.py::test_lookup_devuelve_producto_y_lote` | PASS | devuelve producto, stock total y próximo lote |
| FR-2 | `test_sales.py::test_sin_stock_no_hay_venta` + `test_sales_routes.py::test_segunda_venta_cuando_queda_una_unidad` | PASS | 409 sin crear venta |
| FR-3 | `test_fefo.py::test_el_primero_en_vencer_es_el_que_sale` + `test_sales.py::test_venta_descuenta_del_lote_mas_proximo` | PASS | decremento de una unidad del lote más próximo |
| FR-4 | `test_sales.py::test_carrera_entre_dos_cajas_da_conflicto` | PASS | la transacción de DynamoDB condiciona `quantity > 0`; el doble simula la carrera |
| FR-5 | `test_fefo.py::test_la_venta_congela_precio_del_producto_y_costo_del_lote` | PASS | precio del producto y costo del lote congelados en la línea |
| FR-6 | `test_fefo.py::test_un_lote_vencido_se_saltea_y_se_reporta` + `test_sales.py::test_el_lote_vencido_se_saltea_en_la_venta` | PASS | se saltea y se informa al empleado |
| FR-7 | `test_sales.py::test_venta_descuenta_del_lote_mas_proximo` | PASS | auditoría `SALE_COMPLETED`; métrica `SaleCompleted` pendiente de EMF |
| FR-8 | `DynamoSaleRepository.register` (segundo update con `status = EXHAUSTED`) | PARTIAL | best-effort: si falla, el stock ya está correcto; falta una prueba de integración con DynamoDB |

## Verificaciones manuales
- [x] Abrir `/scanner` como empleado.
- [x] Consultar por código manual (la cámara necesita permiso y un dispositivo real).
- [x] Confirmar la venta y ver el mensaje con precio y vencimiento del lote consumido.
- [ ] Escanear con cámara en un teléfono real (requiere HTTPS, ya provisto por CloudFront).

## Criterios de terminación
- [x] FR con PASS o PARTIAL justificado.
- [x] Pruebas y lint en verde.
- [ ] Prueba de integración contra DynamoDB real para la transacción (post-MVP inmediato).

## Archivos fuera de alcance
Ninguno.

## Veredicto
APPROVED (FR-8 parcial).

## Pendientes
- Emitir la métrica EMF `SaleCompleted` (queda para cuando se agregue el dashboard de ventas).
- Venta de más de una unidad por escaneo: fuera de alcance del MVP, igual que el original.
