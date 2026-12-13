# Spec 003 — Venta FEFO con escaneo móvil

Estado: approved
Prioridad: alta
Depende de: 002

## Contexto y objetivo
El kiosco vende desde un celular: el empleado escanea un código, ve precio y stock, y confirma la
venta. El stock debe salir en orden **FEFO** (first expired, first out) para que el lote más viejo se
venda antes de vencerse. La app original implementa FEFO con `ORDER BY FECHAVENCIMIENTO ASC` y
descuenta una unidad; en DynamoDB el orden debe venir de la sort key.

## Usuarios / actores
- Empleado (`EMPLEADO`): escanea y vende.
- Dueño (`JEFE`): también puede vender y revisar ventas.

## Historias de usuario
- US-1. Como empleado, quiero escanear un código y ver precio y stock disponible para no vender lo
  que no tengo.
- US-2. Como empleado, quiero que el sistema elija el lote para no tener que pensar en vencimientos.
- US-3. Como dueño, quiero que cada venta registre el lote y su costo para que el margen sea real.

## Requisitos funcionales (EARS)
- FR-1: CUANDO se escanea un código, EL SISTEMA DEBE devolver nombre del producto, precio de venta,
  stock total y el próximo lote a consumir (vencimiento más próximo con cantidad > 0).
- FR-2: SI el producto no tiene ningún lote disponible, ENTONCES EL SISTEMA DEBE responder 409 y NO
  DEBE crear la venta.
- FR-3: CUANDO se confirma una venta, EL SISTEMA DEBE descontar exactamente una unidad del lote con
  vencimiento más próximo que aún tenga stock.
- FR-4: CUANDO dos ventas compiten por la última unidad del mismo lote, EL SISTEMA DEBE aceptar solo
  una y DEBE rechazar la otra con 409.
- FR-5: CUANDO se registra una venta, EL SISTEMA DEBE guardar la foto del costo del lote consumido y
  el precio aplicado, ambos como enteros en centavos.
- FR-6: SI el lote más próximo ya está vencido al momento de la venta, ENTONCES EL SISTEMA DEBE
  saltearlo, seleccionar el siguiente y DEBE marcarlo para el reporte de vencimientos.
- FR-7: CUANDO se completa una venta, EL SISTEMA DEBE agregar un registro de auditoría y DEBE emitir
  la métrica `SaleCompleted`.
- FR-8: MIENTRAS la cantidad de un lote llegue a cero, EL SISTEMA DEBE marcarlo como agotado pero NO
  DEBE borrarlo.

## Requisitos no funcionales
- Consulta de escaneo p95 < 150 ms; confirmación de venta p95 < 400 ms.
- El descuento debe ser atómico: actualización condicional en DynamoDB sobre `quantity > 0`.
- La regla de dominio (qué lote) es pura y se prueba sin AWS.

## Casos límite
- Código inexistente: 404 con mensaje claro.
- Venta de un producto cuyos lotes están todos vencidos: se trata como sin stock, 409, y se marca.
- El escáner lee dos veces seguidas: la segunda devuelve 409 (stock ya en cero o límite de tasa).
- Sesión vencida entre escaneo y confirmación: 401 y no se crea la venta.

## Fuera de alcance
- Vender más de una unidad por escaneo (la app original vende una; multi-cantidad es post-MVP).
- Devoluciones y reembolsos.
- Integración de cobro (solo efectivo, sin caja registradora).

## Criterios de terminación
- Tres lotes con vencimientos distintos: la venta consume el más próximo.
- Prueba de concurrencia: una venta exitosa y otra con 409.
- El detalle de venta guarda la foto del costo y el precio.
- El lote vencido se saltea y queda reportado.
